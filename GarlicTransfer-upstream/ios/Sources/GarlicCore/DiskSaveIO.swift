import Foundation
import CZlib
#if canImport(Darwin)
import Darwin
#elseif canImport(Glibc)
import Glibc
#endif
#if canImport(CryptoKit)
import CryptoKit
#endif

/// Private staging and bounded file I/O for save processing.
public enum DiskSaveIO {
    public static let blockSize=256*1024
    public static func checksum(_ data:Data,previous:UInt32=0)->UInt32 {
        data.withUnsafeBytes {p in
            UInt32(CZlib.crc32(uLong(previous),p.bindMemory(to:Bytef.self).baseAddress,uInt(p.count)))
        }
    }
    public static func writeNewFile(_ url:URL,body:(FileHandle)throws->Void)throws {
        let fm=FileManager.default
        let descriptor=url.withUnsafeFileSystemRepresentation { path -> Int32 in
            guard let path else{return -1}
            return open(path,O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC,mode_t(0o600))
        }
        guard descriptor>=0 else{throw WorkerError.invalid("Cannot create private staging file.")}
        let out=FileHandle(fileDescriptor:descriptor,closeOnDealloc:true)
        do {
            #if os(iOS)
            try fm.setAttributes([.protectionKey:FileProtectionType.completeUntilFirstUserAuthentication],ofItemAtPath:url.path)
            #endif
            try body(out)
            try out.close()
        } catch {
            try? out.close()
            try? fm.removeItem(at:url)
            throw error
        }
    }
    public static func copy(_ source:URL,to out:FileHandle,expected:Int,onBlock:(Data)->Void={_ in})throws {
        let input=try FileHandle(forReadingFrom:source)
        defer{try? input.close()}
        var count=0
        while count<expected {
            try BlockingIO.checkCancellation()
            let requested=min(blockSize,expected-count)
            guard let bytes=try input.read(upToCount:requested),!bytes.isEmpty,bytes.count<=requested else{throw WorkerError.invalid("Save changed while reading.")}
            try out.write(contentsOf:bytes);onBlock(bytes);count+=bytes.count
        }
        guard (try input.read(upToCount:1) ?? Data()).isEmpty else{throw WorkerError.invalid("Save changed while reading.")}
    }
    #if canImport(CryptoKit)
    /// Verify the staged bytes before the copy is committed to a queue or restore.
    public static func verifyDownloadedCopy(_ url:URL,size:UInt64,sha256:String)throws->String {
        let input=try FileHandle(forReadingFrom:url)
        defer{try? input.close()}
        return try verifyDownloadedCopy(input,size:size,sha256:sha256)
    }
    public static func verifyDownloadedCopy(_ input:FileHandle,size:UInt64,sha256:String,blockBytes:Int=blockSize,onBlock:(Data)->Void={_ in})throws->String {
        guard size>0,blockBytes>0,sha256.utf8.count==64,PairingWire.hexBytes(sha256) != nil else {
            throw WorkerError.invalid("Download checksum unavailable. Download the save again.")
        }
        var hash=SHA256(),count:UInt64=0
        while count<size {
            try BlockingIO.checkCancellation()
            let n=Int(min(UInt64(blockBytes),size-count))
            guard let data=try input.read(upToCount:n),data.count==n else{throw WorkerError.invalid("Original download size changed.")}
            count+=UInt64(data.count)
            hash.update(data:data)
            onBlock(data)
        }
        guard (try input.read(upToCount:1) ?? Data()).isEmpty else{throw WorkerError.invalid("Original download size changed.")}
        let digest=PairingWire.hex(Data(hash.finalize()))
        guard count==size,digest==sha256.lowercased() else {
            throw WorkerError.invalid("Original download checksum does not match.")
        }
        return digest
    }
    #endif
    public static func prefix(_ url:URL,count:Int)throws->Data {
        let input=try FileHandle(forReadingFrom:url);defer{try? input.close()}
        return try input.read(upToCount:count) ?? Data()
    }
    /// ZIP method 8 uses raw DEFLATE, not a zlib-wrapped stream.
    static func inflateRaw(_ data:Data,range:Range<Int>,emit:(Data)throws->Void)throws {
        var stream=z_stream()
        guard inflateInit2_(&stream,-15,ZLIB_VERSION,Int32(MemoryLayout<z_stream>.size))==Z_OK else{throw WorkerError.invalid("Cannot initialize ZIP decoder.")}
        defer{inflateEnd(&stream)}
        var cursor=range.lowerBound,ended=false
        var output=[UInt8](repeating:0,count:blockSize)
        while !ended {
            try BlockingIO.checkCancellation()
            let end=min(cursor+blockSize,range.upperBound)
            var input=Array(data[cursor..<end])
            let inputCount=input.count
            var consumed=0
            try input.withUnsafeMutableBufferPointer {src in
                stream.next_in=src.baseAddress
                stream.avail_in=uInt(inputCount)
                repeat {
                    try BlockingIO.checkCancellation()
                    let before=stream.avail_in
                    let status=output.withUnsafeMutableBufferPointer {dst -> Int32 in
                        stream.next_out=dst.baseAddress
                        stream.avail_out=uInt(dst.count)
                        return inflate(&stream,Z_NO_FLUSH)
                    }
                    let produced=blockSize-Int(stream.avail_out)
                    if produced>0 {try emit(Data(output.prefix(produced)))}
                    if status==Z_STREAM_END {ended=true;break}
                    guard status==Z_OK || (status==Z_BUF_ERROR && stream.avail_in==0),
                          produced>0 || stream.avail_in<before || stream.avail_in==0 else {
                        throw WorkerError.invalid("Invalid compressed ZIP entry.")
                    }
                    if produced==0 && stream.avail_in==0 {break}
                } while stream.avail_in>0 || stream.avail_out==0
                consumed=inputCount-Int(stream.avail_in)
                stream.next_in=nil
            }
            cursor+=consumed
            if !ended && consumed==0 {throw WorkerError.invalid("Truncated ZIP entry.")}
        }
        guard cursor==range.upperBound else{throw WorkerError.invalid("Unexpected trailing compressed ZIP data.")}
    }
    /// Write ZIP32 stored entries directly to disk, patching CRCs after
    /// streaming each file. The central directory is the only retained data.
    // Combine verified single-image results without altering their names or
    // bytes. Do not silently overwrite duplicate names or publish partial ZIPs.
    public static func exportEncryptedBatch(_ sources:[URL],to destination:URL,staging:URL,limit:Int=WorkerClient.maxRemoteInput)throws {
        guard !sources.isEmpty,sources.count<10000,limit>0,limit<=WorkerClient.maxRemoteInput else{throw WorkerError.invalid("Invalid batch export size.")}
        let fm=FileManager.default
        let root=staging.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        var entries:[(name:String,url:URL)]=[],names=Set<String>(),total=0
        for source in sources {
            try BlockingIO.checkCancellation()
            let folder=root.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try fm.createDirectory(at:folder,withIntermediateDirectories:false)
            let item=try SaveOwner.extractEncryptedResult(at:source,to:folder,limit:limit-total)
            guard names.insert(item.name.lowercased()).inserted else{throw WorkerError.invalid("Two results have the same save filename. Select one per filename or export them separately.")}
            let size=try item.url.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
            guard size>0,size<=limit-total else{throw WorkerError.invalid("Combined export exceeds 1 GiB. Select fewer saves.")}
            total+=size;entries.append(item)
        }
        try storedZIP(entries,to:destination,limit:limit)
    }
    public static func storedZIP(_ files:[(name:String,url:URL)],to destination:URL,limit:Int)throws {
        guard !files.isEmpty,files.count<10000,limit>0,limit<=WorkerClient.maxRemoteInput else{throw WorkerError.invalid("Invalid ZIP limits.")}
        try writeNewFile(destination){out in
            var central=Data(),names=Set<String>()
            func u16(_ n:UInt16,_ d:inout Data){d.append(DownloadWire.le16(n))}
            func u32(_ n:UInt32,_ d:inout Data){d.append(DownloadWire.le32(n))}
            for file in files {
                try BlockingIO.checkCancellation()
                let name=Data(file.name.utf8)
                let parts=file.name.split(separator:"/",omittingEmptySubsequences:false)
                let v=try file.url.resourceValues(forKeys:[.fileSizeKey,.isRegularFileKey,.isSymbolicLinkKey])
                let off=Int(try out.offset())
                guard !name.isEmpty,name.count<=1024,!file.name.contains("\\"),!file.name.contains(":"),!file.name.contains("\0"),
                      !parts.contains(where:{$0.isEmpty || $0=="." || $0==".."}),names.insert(file.name.lowercased()).inserted,
                      v.isRegularFile==true,v.isSymbolicLink != true,let size=v.fileSize,size>=0,
                      size<=limit-off-30-name.count else{throw WorkerError.invalid("Prepared ZIP exceeds the size limit or contains unsafe paths.")}
                var header=Data()
                u32(0x04034b50,&header);u16(20,&header);u16(0x800,&header);u16(0,&header);u16(0,&header);u16(33,&header)
                u32(0,&header);u32(UInt32(size),&header);u32(UInt32(size),&header);u16(UInt16(name.count),&header);u16(0,&header)
                header.append(name);try out.write(contentsOf:header)
                var crc:UInt32=0
                try copy(file.url,to:out,expected:size){crc=checksum($0,previous:crc)}
                let end=try out.offset()
                try out.seek(toOffset:UInt64(off+14));try out.write(contentsOf:DownloadWire.le32(crc));try out.seek(toOffset:end)
                u32(0x02014b50,&central);u16(20,&central);u16(20,&central);u16(0x800,&central);u16(0,&central);u16(0,&central);u16(33,&central)
                u32(crc,&central);u32(UInt32(size),&central);u32(UInt32(size),&central);u16(UInt16(name.count),&central)
                for _ in 0..<4 {u16(0,&central)}
                u32(0,&central);u32(UInt32(off),&central);central.append(name)
            }
            let offset=Int(try out.offset())
            guard central.count+22<=limit-offset else{throw WorkerError.invalid("Prepared ZIP exceeds worker input limit.")}
            try out.write(contentsOf:central)
            var end=Data()
            u32(0x06054b50,&end);u16(0,&end);u16(0,&end);u16(UInt16(files.count),&end);u16(UInt16(files.count),&end)
            u32(UInt32(central.count),&end);u32(UInt32(offset),&end);u16(0,&end)
            try out.write(contentsOf:end)
        }
    }
}
