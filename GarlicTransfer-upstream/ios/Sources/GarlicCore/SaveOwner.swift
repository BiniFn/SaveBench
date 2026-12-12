import Foundation
import CZlib

public enum SaveOwner {
    private static func invalid() -> WorkerError { .invalid("Invalid or unsupported save ownership metadata") }
    private static func u16<B:RandomAccessCollection>(_ b:B,_ p:Int) throws -> Int where B.Index == Int,B.Element == UInt8 {
        guard p >= 0,p <= b.count-2 else { throw invalid() }
        return Int(b[p]) | Int(b[p+1]) << 8
    }
    private static func u32<B:RandomAccessCollection>(_ b:B,_ p:Int) throws -> Int where B.Index == Int,B.Element == UInt8 {
        let lo = try u16(b,p), hi = try u16(b,p+2)
        return lo | hi << 16
    }
    public static func fromSFO(_ data:Data) throws -> String {
        let owner=try sfoOwner(data)
        guard owner != "0000000000000000" else{throw invalid()}
        return owner
    }
    private static func sfoOwner(_ data:Data) throws -> String {
        let b = Array(data)
        guard b.count >= 20,b.count <= 32768,Array(b.prefix(4)) == [0,80,83,70],try u32(b,4) == 0x101 else { throw invalid() }
        let keys = try u32(b,8), values = try u32(b,12), count = try u32(b,16)
        guard count > 0,count <= (b.count-20)/16, keys >= 20+count*16, keys < values, values <= b.count else { throw invalid() }
        var names = Set<String>(), ranges:[Range<Int>] = [], owner:String?
        for i in 0..<count {
            let p = 20+i*16, k = keys + (try u16(b,p)), length = try u32(b,p+4), capacity = try u32(b,p+8), start = values + (try u32(b,p+12))
            guard k < values, let end = b[k..<values].firstIndex(of:0), end > k,
                let name = String(bytes:b[k..<end],encoding:.ascii), names.insert(name).inserted,
                length <= capacity,start <= b.count,capacity <= b.count-start else { throw invalid() }
            let range = start..<(start+capacity)
            guard !ranges.contains(where: { $0.overlaps(range) }) else { throw invalid() }
            if capacity > 0 { ranges.append(range) }
            if name == "ACCOUNT_ID" {
                guard length == 8 else { throw invalid() }
                owner = b[start..<start+8].map { String(format:"%02x",Int($0)) }.joined()
            }
        }
        guard let owner else { throw invalid() }
        return owner
    }
    // Read metadata only; never extract paths to the filesystem.
    public static func fromZIP(_ data:Data) throws -> String? {
        guard data.count >= 22,data.count <= WorkerClient.maxRemoteInput else { throw invalid() }
        let b = data
        var eocd:Int?
        for p in stride(from:b.count-22,through:max(0,b.count-65557),by:-1) {
            if try u32(b,p) == 0x06054b50, p+22+(try u16(b,p+20)) == b.count { eocd = p; break }
        }
        guard let e = eocd,try u16(b,e+4) == 0,try u16(b,e+6) == 0 else { throw invalid() }
        let count = try u16(b,e+10), directorySize = try u32(b,e+12), offset = try u32(b,e+16)
        guard count == (try u16(b,e+8)),count < 65535,count <= 10000,offset <= e,directorySize == e-offset else { throw invalid() }
        var pos = offset, owners = Set<String>(), paths = Set<String>(), found = 0
        for _ in 0..<count {
            guard pos <= e-46,try u32(b,pos) == 0x02014b50 else { throw invalid() }
            let flags = try u16(b,pos+8), method = try u16(b,pos+10), checksum = try u32(b,pos+16), packed = try u32(b,pos+20), size = try u32(b,pos+24)
            let n = try u16(b,pos+28), extra = try u16(b,pos+30), comment = try u16(b,pos+32), disk = try u16(b,pos+34), local = try u32(b,pos+42)
            let next = pos+46+n+extra+comment
            guard next <= e,disk == 0 else { throw invalid() }
            let nameBytes = Array(b[pos+46..<pos+46+n])
            pos = next
            guard let name = String(bytes:nameBytes,encoding:.utf8) else { continue }
            let parts = name.split(separator:"/",omittingEmptySubsequences:false)
            guard parts.count >= 2,parts.suffix(2).map(String.init) == ["sce_sys","param.sfo"] else { continue }
            guard !parts.contains(where: { $0.isEmpty || $0 == "." || $0 == ".." }), !name.contains("\\"),
                paths.insert(name).inserted,flags & 0x41 == 0,packed <= 65536,
                local <= offset-30,try u32(b,local) == 0x04034b50,
                try u16(b,local+6) == flags,try u16(b,local+8) == method else { throw invalid() }
            let entry=Entry(name:name,flags:flags,method:method,checksum:UInt32(checksum),packed:packed,size:size,local:local,directory:false)
            owners.insert(try fromSFO(entryBytes(b,entry,offset:offset,limit:32768)));found+=1
            guard found <= 128,owners.count == 1 else { throw WorkerError.invalid("Decrypted result contains conflicting account IDs") }
        }
        guard pos == e else { throw invalid() }
        return owners.first
    }

    public struct HandoffEntry: Sendable {
        public let name: String
        public let bytes: Data
        public init(name:String,bytes:Data) { self.name=name; self.bytes=bytes }
    }
    private struct Entry {
        let name:String
        let flags:Int
        let method:Int
        let checksum:UInt32
        let packed:Int
        let size:Int
        let local:Int
        let directory:Bool
    }
    private static func handoffEntries<B:RandomAccessCollection>(_ b:B,ceiling:Int=WorkerClient.maxRemoteInput) throws -> ([Entry],Int) where B.Index == Int,B.Element == UInt8 {
        guard ceiling>0,ceiling<=WorkerClient.maxRemoteInput,b.count >= 22,b.count <= ceiling else { throw invalid() }
        var end:Int?
        for p in stride(from:b.count-22,through:max(0,b.count-65557),by:-1) {
            if try u32(b,p) == 0x06054b50,p+22+(try u16(b,p+20)) == b.count { end=p; break }
        }
        guard let e=end,try u16(b,e+4)==0,try u16(b,e+6)==0 else { throw invalid() }
        let count=try u16(b,e+10), offset=try u32(b,e+16)
        guard count>0,count<=10000,count == (try u16(b,e+8)),offset<=e,try u32(b,e+12)==e-offset else { throw invalid() }
        var entries:[Entry]=[], names=Set<String>(), pos=offset, total=0
        for _ in 0..<count {
            guard pos<=e-46,try u32(b,pos)==0x02014b50 else { throw invalid() }
            let flags=try u16(b,pos+8), method=try u16(b,pos+10), checksum=try u32(b,pos+16), packed=try u32(b,pos+20), size=try u32(b,pos+24)
            let n=try u16(b,pos+28), extra=try u16(b,pos+30), comment=try u16(b,pos+32), disk=try u16(b,pos+34), attrs=try u32(b,pos+38), local=try u32(b,pos+42)
            let next=pos+46+n+extra+comment
            guard next<=e,disk==0,flags & 0x41 == 0,[0,8].contains(method),let name=String(bytes:b[pos+46..<pos+46+n],encoding:.utf8),!name.isEmpty,!name.contains("\\"),!name.contains("\0"),!name.contains(":") else { throw invalid() }
            let directory=name.hasSuffix("/")
            let path=directory ? String(name.dropLast()) : name
            let parts=path.split(separator:"/",omittingEmptySubsequences:false)
            let kind=(attrs >> 16) & 0xf000
            guard !parts.contains(where:{$0.isEmpty || $0=="." || $0==".."}),
                names.insert(path.lowercased()).inserted,
                kind==0 || kind==(directory ? 0x4000 : 0x8000),
                size<=ceiling-total else { throw invalid() }
            total += size
            entries.append(Entry(name:name,flags:flags,method:method,checksum:UInt32(checksum),packed:packed,size:size,local:local,directory:directory))
            pos=next
        }
        guard pos==e else { throw invalid() }
        return (entries,offset)
    }
    private static func entryBytes(_ b:Data,_ item:Entry,offset:Int,limit:Int)throws->Data {
        guard item.size<=limit else{throw invalid()}
        var bytes=Data()
        bytes.reserveCapacity(item.size)
        try streamEntry(b,item,offset:offset){bytes.append($0)}
        return bytes
    }
    public static func validateEncryptArchive(_ data:Data) throws {
        let b=Data(data)
        let (entries,_)=try handoffEntries(b)
        let metadata=entries.filter{!$0.directory && $0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}
        guard metadata.count==1 else { throw WorkerError.invalid("Encrypt requires a ZIP containing exactly one decrypted save.") }
        guard try fromZIP(data) != nil else { throw invalid() }
    }
    // Apple Files/Finder ZIPs include AppleDouble metadata under __MACOSX.
    // Ignore only bounded, verified AppleDouble sidecars with a matching real
    // file. Unrecognized or orphaned files still fail slot validation.
    private static func decryptedFiles(_ files:[Entry],read:(Entry)throws->Data)throws->[Entry] {
        let names=Set(files.map(\.name))
        return try files.filter { file in
            let parts=file.name.split(separator:"/",omittingEmptySubsequences:false)
            guard parts.count>=2,parts.first=="__MACOSX",
                  let last=parts.last,last.hasPrefix("._"),last.count>2,
                  file.size>=26,file.size<=1024*1024 else{return true}
            let original=(parts.dropFirst().dropLast().map(String.init)+[String(last.dropFirst(2))]).joined(separator:"/")
            guard names.contains(original),!original.hasPrefix("__MACOSX/") else{return true}
            let bytes=try read(file)
            return !(bytes.prefix(4).elementsEqual([0,5,22,7]))
        }
    }
    /// Split an exported decrypted game ZIP into independent worker inputs.
    /// Preserve the existing single-save format, and never silently omit data
    /// outside a recognized slot in a multi-save archive.
    public static func importDecryptedArchives(_ data:Data,limit:Int)throws->[HandoffEntry] {
        let b=Data(data)
        let (entries,offset)=try handoffEntries(b,ceiling:SaveInputBudget.currentBufferedLimit(ceiling:WorkerClient.maxRemoteInput))
        let allFiles=entries.filter{!$0.directory}
        let files=try decryptedFiles(allFiles){try entryBytes(b,$0,offset:offset,limit:1024*1024)}
        let metadata=files.filter{$0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}
        guard !metadata.isEmpty else {
            throw WorkerError.invalid("No decrypted save metadata found. For encrypted images, choose Decrypt or Resign.")
        }
        if metadata.count==1 && data.count<=limit {
            try validateEncryptArchive(data)
            for file in files {
                try BlockingIO.checkCancellation()
                _=try entryBytes(b,file,offset:offset,limit:limit)
            }
            if files.count != allFiles.count {
                let cleaned=try storedZIP(files.map{HandoffEntry(name:$0.name,bytes:try entryBytes(b,$0,offset:offset,limit:limit))},limit:limit)
                return [HandoffEntry(name:"workspace.zip",bytes:cleaned)]
            }
            return [HandoffEntry(name:"workspace.zip",bytes:data)]
        }
        guard metadata.count<=512 else{throw WorkerError.invalid("Too many decrypted save slots")}
        let suffix="sce_sys/param.sfo"
        let roots=metadata.map{String($0.name.dropLast(suffix.count))}.sorted()
        for (index,root) in roots.enumerated() {
            guard !roots.enumerated().contains(where:{$0.offset != index && root.hasPrefix($0.element)}) else {
                throw WorkerError.invalid("Nested decrypted save slots are ambiguous.")
            }
        }
        var groups:[String:[Entry]]=[:]
        for file in files {
            try BlockingIO.checkCancellation()
            guard let root=roots.first(where:{file.name.hasPrefix($0)}) else {
                throw WorkerError.invalid("File is outside every decrypted save slot: "+file.name)
            }
            groups[root,default:[]].append(file)
        }
        var result:[HandoffEntry]=[],used=Set<String>()
        for (index,root) in roots.enumerated() {
            try BlockingIO.checkCancellation()
            let group=groups[root] ?? []
            let names=Set(group.map{String($0.name.dropFirst(root.count))})
            guard names.contains("chives.json"),names.contains("sce_sys/keystone"),names.contains("sce_sys/param.sfo") else {
                throw WorkerError.invalid("Incomplete decrypted save slot: "+root+" (chives.json, param.sfo and keystone are required).")
            }
            var total=0,contents:[HandoffEntry]=[]
            for file in group {
                try BlockingIO.checkCancellation()
                guard file.size<=limit-total else{throw WorkerError.invalid("A decrypted save slot exceeds the \(limit / (1024 * 1024)) MiB worker limit.")}
                let bytes=try entryBytes(b,file,offset:offset,limit:limit)
                contents.append(HandoffEntry(name:String(file.name.dropFirst(root.count)),bytes:bytes))
                total+=bytes.count
            }
            let archive=try storedZIP(contents,limit:limit)
            try validateEncryptArchive(archive)
            let slot=root.split(separator:"/").last.map(String.init) ?? "workspace"
            let base=String(slot.prefix(48))
            var name=base+".zip"
            if name.utf8.count>255 || !used.insert(name.lowercased()).inserted {
                name="slot-"+String(index+1)+"-"+UUID().uuidString+".zip"
                used.insert(name.lowercased())
            }
            result.append(HandoffEntry(name:name,bytes:archive))
        }
        return result
    }
    /// External encrypted PS5 ZIPs can have wrapper folders and multiple images.
    /// Reject mixed or unknown payloads rather than silently skipping save files.
    public static func importEncryptedImages(_ data:Data,limit:Int)throws->[HandoffEntry] {
        let b=Data(data)
        let (entries,offset)=try handoffEntries(b,ceiling:SaveInputBudget.currentBufferedLimit(ceiling:WorkerClient.maxRemoteInput))
        if entries.contains(where:{!$0.directory && $0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}) {
            throw WorkerError.invalid("This ZIP contains already decrypted saves. Select Encrypt, then Import files.")
        }
        var result:[HandoffEntry]=[],names=Set<String>()
        for entry in entries where !entry.directory {
            try BlockingIO.checkCancellation()
            let parts=entry.name.split(separator:"/")
            guard let last=parts.last else{throw invalid()}
            let name=String(last)
            if parts.first=="__MACOSX" || name==".DS_Store" {continue}
            guard name.utf8.count<=255,!name.utf8.contains(where:{$0<32 || $0==127}),
                  entry.size>=ps5EncryptedImageHeaderSize,entry.size<=limit,result.count<512 else {
                throw WorkerError.invalid("Encrypted ZIP contains an unsupported file or an image over \(limit / (1024 * 1024)) MiB: "+name)
            }
            let bytes=try entryBytes(b,entry,offset:offset,limit:limit)
            guard isPS5EncryptedImageHeader(bytes) else{
                throw WorkerError.invalid("Not an encrypted PS5 save image: "+name+". Decrypted saves belong under Encrypt.")
            }
            guard names.insert(name.lowercased()).inserted else{throw WorkerError.invalid("ZIP has duplicate save image names: "+name)}
            result.append(HandoffEntry(name:name,bytes:bytes))
        }
        guard !result.isEmpty else{throw WorkerError.invalid("No encrypted PS5 save images found in ZIP.")}
        return result
    }
    /// Extract only the expected IPA, never arbitrary artifact paths.
    public static func updateIPA(_ data:Data,expected:AppBuildVersion?=nil)throws->Data {
        // Preserve the existing unrelated update archive safety bound.
        let (entries,offset)=try handoffEntries(data,ceiling:200*1024*1024)
        guard entries.count==1,let entry=entries.first,!entry.directory,entry.size>22,
              (entry.name=="GarlicTransfer-iOS-prototype-unsigned.ipa" || AppBuildVersion(ipaFilename:entry.name,build:1) != nil) else {
            throw WorkerError.invalid("Unexpected update artifact contents.")
        }
        if let expected,entry.name != expected.ipaFilename {
            throw WorkerError.invalid("Actions IPA filename does not match its build.")
        }
        var bytes=Data()
        try streamEntry(data,entry,offset:offset){bytes.append($0)}
        return try validateRawUpdateIPA(bytes,expected:expected)
    }
    public static func validateRawUpdateIPA(_ bytes:Data,expected:AppBuildVersion?=nil)throws->Data {
        let (entries,offset)=try handoffEntries(bytes,ceiling:200*1024*1024)
        let app="Payload/GarlicTransferIOS.app/"
        guard entries.allSatisfy({$0.name=="Payload/" || $0.name.hasPrefix(app)}),
              let info=entries.first(where:{$0.name==app+"Info.plist" && !$0.directory}),info.size<=65536,
              let executable=entries.first(where:{$0.name==app+"GarlicTransferIOS" && !$0.directory}),executable.size>=32 else {
            throw WorkerError.invalid("The downloaded IPA does not contain the expected GarlicTransfer application.")
        }
        var plist=Data()
        try streamEntry(bytes,info,offset:offset){plist.append($0)}
        guard let values=try PropertyListSerialization.propertyList(from:plist,options:[],format:nil) as? [String:Any],
              values["CFBundleIdentifier"] as? String=="dev.garlictransfer.ios",
              values["CFBundleExecutable"] as? String=="GarlicTransferIOS",
              let version=values["CFBundleShortVersionString"] as? String,values["GarlicBuildVersion"] as? String==version,
              let number=values["CFBundleVersion"] as? String,values["GarlicBuildNumber"] as? String==number,
              let build=Int(number),let actual=AppBuildVersion(version:version,build:build),
              actual.version==version,String(build)==number,expected==nil || actual==expected else {
            throw WorkerError.invalid("Downloaded IPA identity or version does not match the update.")
        }
        var header=Data()
        try streamEntry(bytes,executable,offset:offset){block in
            if header.count<32 {header.append(contentsOf:block.prefix(32-header.count))}
        }
        guard try u32(header,0)==0xfeedfacf,try u32(header,4)==0x0100000c,try u32(header,12)==2,
              try u32(header,16)>0,try u32(header,16)<=u32(header,20)/8,
              try u32(header,20)<=executable.size-32 else {
            throw WorkerError.invalid("Downloaded IPA executable is not a supported arm64 Mach-O.")
        }
        return bytes
    }
    public static let ps5EncryptedImageHeaderSize=0x860
    public static func isPS5EncryptedImageHeader(_ bytes:Data)->Bool {
        // Upstream treats 0x01 as PS4 and reads the full 96-byte embedded key for PS5.
        bytes.count>=ps5EncryptedImageHeaderSize && bytes.first != 1 &&
            bytes.dropFirst(0x800).prefix(8).elementsEqual("pfsSKKey".utf8)
    }
    private static func validateProcessedImage(_ bytes:Data)throws {
        guard isPS5EncryptedImageHeader(bytes) else {
            throw WorkerError.invalid("Invalid returned PS5 image.")
        }
    }
    public static func encryptedRestoreImage(_ data:Data,limit:Int)throws->HandoffEntry {
        let image=try encryptedImage(data,limit:limit)
        try validateProcessedImage(image.bytes)
        return image
    }
    public static func encryptedImage(_ data:Data,limit:Int) throws -> HandoffEntry {
        let b=Data(data)
        let (entries,offset)=try handoffEntries(b,ceiling:SaveInputBudget.currentBufferedLimit(ceiling:WorkerClient.maxRemoteInput))
        guard entries.count==1,let entry=entries.first,!entry.directory,!entry.name.contains("/"),entry.size>0,entry.size<=limit else {
            throw WorkerError.invalid("Expected exactly one encrypted image within the supported size limit.")
        }
        let bytes=try entryBytes(b,entry,offset:offset,limit:limit)
        return HandoffEntry(name:entry.name,bytes:bytes)
    }
}


extension SaveOwner {
    public static func validTitle(_ id:String)->Bool {id.range(of:"^PPSA[0-9]{5}$",options:.regularExpression) != nil}
    public static func patchRegionSFO(_ original:Data,target:String)throws->(Data,String) {
        guard validTitle(target) else {throw WorkerError.invalid("Enter PPSA followed by five digits")}
        var b=Array(original)
        guard b.count>=20,b.count<=32768,Array(b.prefix(4))==[0,80,83,70],try u32(b,4)==0x101 else {throw invalid()}
        let keys=try u32(b,8),values=try u32(b,12),count=try u32(b,16)
        guard count>0,count<=(b.count-20)/16,keys>=20+count*16,keys<values,values<=b.count else {throw invalid()}
        var fields:[Range<Int>]=[],capacities:[Range<Int>]=[],names=Set<String>(),source:String?
        for i in 0..<count {
            let p=20+i*16,k=keys+(try u16(b,p)),length=try u32(b,p+4),capacity=try u32(b,p+8),start=values+(try u32(b,p+12))
            guard k<values,let end=b[k..<values].firstIndex(of:0),end>k,let name=String(bytes:b[k..<end],encoding:.ascii),names.insert(name).inserted,length<=capacity,start<=b.count,capacity<=b.count-start else {throw invalid()}
            let span=start..<start+capacity
            guard !capacities.contains(where:{$0.overlaps(span)}) else{throw invalid()}
            if capacity>0 {capacities.append(span)}
            fields.append(start..<start+length)
            if name=="TITLE_ID" {
                guard try u16(b,p+2)==0x0204,length==9 || (length==10 && b[start+9]==0),let title=String(bytes:b[start..<start+9],encoding:.ascii),validTitle(title) else{throw invalid()}
                source=title
            }
        }
        guard let source else{throw WorkerError.invalid("Missing TITLE_ID in param.sfo")}
        func word(_ v:UInt8)->Bool {(48...57).contains(v)||(65...90).contains(v)||(97...122).contains(v)}
        var locations:[Int]=[]
        for field in fields where field.count>=9 {
            for p in field.lowerBound...field.upperBound-9 {
                guard (p==field.lowerBound || !word(b[p-1])),(p+9==field.upperBound || !word(b[p+9])),
                    b[p]==80,b[p+1]==80,b[p+2]==83,b[p+3]==65,
                    let title=String(bytes:b[p..<p+9],encoding:.ascii),validTitle(title) else{continue}
                guard title==source else{throw WorkerError.invalid("Conflicting title IDs in param.sfo")}
                locations.append(p)
            }
        }
        for p in locations {b.replaceSubrange(p..<p+9,with:target.utf8)}
        return (Data(b),source)
    }
    public static func storedZIP(_ files:[HandoffEntry],limit:Int)throws->Data {
        guard !files.isEmpty,files.count<10000,limit>0,limit<=WorkerClient.maxRemoteInput else{throw invalid()}
        let limit=SaveInputBudget.currentBufferedLimit(ceiling:limit)
        var archive=Data(),central=Data(),names=Set<String>()
        func u16(_ n:UInt16,_ d:inout Data){d.append(DownloadWire.le16(n))}
        func u32(_ n:UInt32,_ d:inout Data){d.append(DownloadWire.le32(n))}
        for f in files {
            let name=Data(f.name.utf8),path=f.name.hasSuffix("/") ? String(f.name.dropLast()) : f.name
            guard !name.isEmpty,name.count<=1024,!f.name.contains("\\"),!f.name.contains(":"),!f.name.contains("\0"),!path.split(separator:"/",omittingEmptySubsequences:false).contains(where:{$0.isEmpty || $0=="." || $0==".."}),names.insert(path.lowercased()).inserted,
                f.bytes.count<=limit-archive.count-30-name.count else{throw WorkerError.invalid("Prepared ZIP exceeds the size limit or contains unsafe paths")}
            let off=UInt32(archive.count),size=UInt32(f.bytes.count),crc=DiskSaveIO.checksum(f.bytes)
            u32(0x04034b50,&archive);u16(20,&archive);u16(0x800,&archive);u16(0,&archive);u16(0,&archive);u16(33,&archive)
            u32(crc,&archive);u32(size,&archive);u32(size,&archive);u16(UInt16(name.count),&archive);u16(0,&archive)
            archive.append(name);archive.append(f.bytes)
            u32(0x02014b50,&central);u16(20,&central);u16(20,&central);u16(0x800,&central);u16(0,&central);u16(0,&central);u16(33,&central)
            u32(crc,&central);u32(size,&central);u32(size,&central);u16(UInt16(name.count),&central)
            for _ in 0..<4 {u16(0,&central)}
            u32(0,&central);u32(off,&central);central.append(name)
        }
        guard central.count+22<=limit-archive.count else{throw WorkerError.invalid("Prepared ZIP exceeds worker input limit")}
        let offset=UInt32(archive.count)
        archive.append(central)
        u32(0x06054b50,&archive);u16(0,&archive);u16(0,&archive)
        u16(UInt16(files.count),&archive);u16(UInt16(files.count),&archive);u32(UInt32(central.count),&archive);u32(offset,&archive);u16(0,&archive)
        return archive
    }
    public struct RegionSample: Sendable {
        public let titleID:String
        public let keystone:Data
    }
    /// Inspect one decrypted workspace without extracting anything to disk.
    /// The keystone must belong to the same root as the verified title metadata.
    public static func regionSample(_ data:Data)throws->RegionSample {
        let b=Data(data)
        let (entries,offset)=try handoffEntries(b)
        let metadata=entries.filter{!$0.directory && $0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}
        guard metadata.count==1,let sfo=metadata.first else {
            throw WorkerError.invalid("Choose a ZIP containing exactly one decrypted save.")
        }
        let root=String(sfo.name.dropLast("sce_sys/param.sfo".count))
        guard let key=entries.first(where:{!$0.directory && $0.name==root+"sce_sys/keystone"}),
              [96,1024].contains(key.size),
              let manifest=entries.first(where:{!$0.directory && $0.name==root+"chives.json"}) else {
            throw WorkerError.invalid("The decrypted save is missing its keystone or workspace metadata.")
        }
        let sfoBytes=try entryBytes(b,sfo,offset:offset,limit:32768)
        let (_,title)=try patchRegionSFO(sfoBytes,target:"PPSA00000")
        let manifestBytes=try entryBytes(b,manifest,offset:offset,limit:1024*1024)
        guard let json=try JSONSerialization.jsonObject(with:manifestBytes) as? [String:Any],
              json["title_id"] as? String==title else {
            throw WorkerError.invalid("Workspace title metadata does not match param.sfo")
        }
        return RegionSample(titleID:title,keystone:try entryBytes(b,key,offset:offset,limit:1024))
    }
    public static func regionSample(at url:URL)throws->RegionSample {
        guard let size=try url.resourceValues(forKeys:[.fileSizeKey]).fileSize,
              size>0,size<=WorkerClient.maxRemoteInput else {throw WorkerError.invalid("Decrypted ZIP exceeds the supported size limit.")}
        return try regionSample(Data(contentsOf:url,options:.mappedIfSafe))
    }
    /// A nil destination keystone means metadata-only conversion: retain the
    /// source keystone. This may not load in games using region-specific keys.
    /// A supplied destination keystone opts into the compatibility path.
    public static func prepareRegion(_ data:Data,target:String,keystone:Data?,limit:Int)throws->Data {
        guard validTitle(target),keystone.map({[96,1024].contains($0.count)}) ?? true,limit>0,limit<=WorkerClient.maxRemoteInput else{throw WorkerError.invalid("Choose a target PPSA and, if provided, its 96- or 1024-byte keystone")}
        let limit=SaveInputBudget.currentBufferedLimit(ceiling:limit)
        guard limit>0 else{throw WorkerError.invalid("Not enough available device memory for ReRegion.")}
        try validateEncryptArchive(data)
        let b=Data(data)
        // Bound both compressed input and expanded payload before allocating.
        let (entries,offset)=try handoffEntries(b,ceiling:limit)
        let sfo=entries.filter{!$0.directory && $0.name.hasSuffix("sce_sys/param.sfo")}
        guard sfo.count==1,let metadata=sfo.first else{throw invalid()}
        let root=String(metadata.name.dropLast("sce_sys/param.sfo".count))
        guard entries.contains(where:{$0.name==root+"chives.json" && !$0.directory}),entries.contains(where:{$0.name==root+"sce_sys/keystone" && !$0.directory}) else {throw WorkerError.invalid("ReRegion requires a decrypted workspace with chives.json, param.sfo and keystone")}
        let original=try entryBytes(b,metadata,offset:offset,limit:32768)
        let (patched,source)=try patchRegionSFO(original,target:target)
        guard source != target else{throw WorkerError.invalid("Choose a different regional title ID.")}
        let omitted=Set(["PS5IMAGE","PS5PARAM","PS5KEY","PS5PARAM_SIZE"].map{root+$0})
        // Match normal decrypted ZIP import: only ignore verified sidecars.
        let sourceFiles=try decryptedFiles(entries.filter{!$0.directory}){try entryBytes(b,$0,offset:offset,limit:1024*1024)}
        var files:[HandoffEntry]=[],total=0
        for e in sourceFiles {
            try BlockingIO.checkCancellation()
            if omitted.contains(e.name) || e.directory {continue}
            guard e.name.hasPrefix(root) else{throw WorkerError.invalid("Unexpected files outside decrypted save root")}
            var bytes:Data
            if e.name==metadata.name {bytes=patched}
            else if e.name==root+"sce_sys/keystone" {
                let originalKey=try entryBytes(b,e,offset:offset,limit:1024)
                guard [96,1024].contains(originalKey.count) else{throw WorkerError.invalid("Invalid source keystone")}
                bytes=keystone ?? originalKey
            }
            else {
                bytes=try entryBytes(b,e,offset:offset,limit:limit)
                if e.name==root+"chives.json" {
                    guard bytes.count<=1024*1024,var json=try JSONSerialization.jsonObject(with:bytes) as? [String:Any],json["title_id"] as? String==source else{throw WorkerError.invalid("Workspace title metadata does not match param.sfo")}
                    json["title_id"]=target;bytes=try JSONSerialization.data(withJSONObject:json,options:[.sortedKeys])
                } else if e.name.lowercased().hasSuffix("/param.sfo") {
                    let (copy,title)=try patchRegionSFO(bytes,target:target)
                    guard title==source else{throw WorkerError.invalid("Conflicting workspace title metadata")}
                    bytes=copy
                }
            }
            guard bytes.count<=limit-total else{throw WorkerError.invalid("Prepared ReRegion archive exceeds worker input limit")}
            total+=bytes.count
            files.append(HandoffEntry(name:e.name,bytes:bytes))
        }
        let result=try storedZIP(files,limit:limit)
        try validateEncryptArchive(result)
        return result
    }
}

extension SaveOwner {
    // Paths and file types are checked by the same bounded ZIP parser used
    // by the encryption handoff. Callers must use a new staging directory.
    /// Read only manifests and declared raster artwork. For desktop SVG
    /// wrappers, extract embedded PNG bytes without rendering or executing SVG.
    public static func importSkinPackages(_ data:Data)throws->[SkinPackage] {
        guard data.count<=32*1024*1024 else{throw WorkerError.invalid("Skin ZIP exceeds 32 MiB.")}
        let b=Data(data)
        let (entries,offset)=try handoffEntries(b,ceiling:200*1024*1024)
        let files=entries.filter{!$0.directory}
        let manifests=files.filter{
            let parts=$0.name.split(separator:"/")
            return parts.last=="skin.json" && parts.first != "__MACOSX"
        }
        guard !manifests.isEmpty,manifests.count<=20 else{throw WorkerError.invalid("ZIP must contain 1–20 skin.json files.")}
        var result:[SkinPackage]=[]
        for manifest in manifests {
            try BlockingIO.checkCancellation()
            let json=try entryBytes(b,manifest,offset:offset,limit:65536)
            let definition=try SkinDefinition(json:json)
            var image:Data?
            let prefix=String(manifest.name.dropLast("skin.json".count))
            for filename in [definition.brandLogo,definition.mascot].compactMap({$0}) {
                let ext=(filename as NSString).pathExtension.lowercased()
                guard ["png","svg"].contains(ext),
                      let entry=files.first(where:{$0.name==prefix+filename}),entry.size<=4*1024*1024 else{continue}
                let bytes=try entryBytes(b,entry,offset:offset,limit:4*1024*1024)
                if ext=="png",bytes.starts(with:[137,80,78,71,13,10,26,10]) {image=bytes;break}
                if ext=="svg",let png=embeddedSkinPNG(bytes) {image=png;break}
            }
            result.append(SkinPackage(definition:definition,mascotPNG:image))
        }
        return result
    }
    // Only decode a data:image/png URI from an SVG image element. No XML
    // entity expansion, remote fetching, HTML, SVG rendering or script execution.
    private static func embeddedSkinPNG(_ data:Data)->Data? {
        guard data.count<=4*1024*1024,let svg=String(data:data,encoding:.utf8),
              let regex=try? NSRegularExpression(pattern:#"<image\b[^>]*?\s(?:xlink:)?href\s*=\s*["']data:image/png;base64,([A-Za-z0-9+/=\r\n]+)["']"#,options:.caseInsensitive),
              let match=regex.firstMatch(in:svg,range:NSRange(svg.startIndex..<svg.endIndex,in:svg)),
              let capture=Range(match.range(at:1),in:svg) else{return nil}
        let encoded=svg[capture].replacingOccurrences(of:"\n",with:"").replacingOccurrences(of:"\r",with:"")
        guard let png=Data(base64Encoded:encoded),png.count<=4*1024*1024,
              png.starts(with:[137,80,78,71,13,10,26,10]) else{return nil}
        return png
    }
    private static func streamEntry(_ b:Data,_ entry:Entry,offset:Int,write:(Data)throws->Void)throws {
        let p=entry.local
        guard [0,8].contains(entry.method),p<=offset-30,try u32(b,p)==0x04034b50,try u16(b,p+6)==entry.flags,try u16(b,p+8)==entry.method else{throw invalid()}
        let n=try u16(b,p+26),extra=try u16(b,p+28),start=p+30+n+extra
        guard start<=offset,entry.packed<=offset-start,b[p+30..<p+30+n].elementsEqual(entry.name.utf8) else{throw invalid()}
        var written=0,crc=UInt32(0)
        func emit(_ bytes:Data)throws {
            guard bytes.count<=entry.size-written else{throw invalid()}
            crc=DiskSaveIO.checksum(bytes,previous:crc)
            try write(bytes)
            written+=bytes.count
        }
        if entry.method==0 {
            guard entry.size==entry.packed else{throw invalid()}
            var cursor=start
            while cursor<start+entry.packed {
                try BlockingIO.checkCancellation()
                let end=min(cursor+DiskSaveIO.blockSize,start+entry.packed)
                try emit(b.subdata(in:cursor..<end));cursor=end
            }
        } else {
            try DiskSaveIO.inflateRaw(b,range:start..<(start+entry.packed),emit:emit)
        }
        guard written==entry.size,crc==entry.checksum else{throw invalid()}
    }
    /// Repack a validated workspace in the stored format consumed by the local helper.
    static func writeStoredArchive(at source:URL,to destination:URL,staging:URL,limit:Int)throws {
        let b=try Data(contentsOf:source,options:.alwaysMapped)
        try validateEncryptArchive(b)
        let (entries,_)=try handoffEntries(b)
        let files=entries.filter{!$0.directory}
        guard files.reduce(0,{$0+$1.size})<=limit else{throw WorkerError.invalid("Expanded local input exceeds 80 MiB.")}
        try FileManager.default.createDirectory(at:staging,withIntermediateDirectories:false)
        defer{try? FileManager.default.removeItem(at:staging)}
        try extractArchive(at:source,to:staging,temporary:true)
        try DiskSaveIO.storedZIP(files.map{(name:$0.name,url:staging.appendingPathComponent($0.name))},to:destination,limit:limit)
    }
    /// Map the archive read-only and stream each entry into a fresh private
    /// staging directory. No full-size uncompressed buffer is allocated.
    public static func extractArchive(at source:URL,to directory:URL,temporary:Bool=false)throws {
        let fm=FileManager.default
        let destination=try directory.resourceValues(forKeys:[.isDirectoryKey,.isSymbolicLinkKey])
        guard destination.isDirectory==true,destination.isSymbolicLink != true,
              try fm.contentsOfDirectory(atPath:directory.path).isEmpty else{throw invalid()}
        let size=try source.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard size>0,size<=WorkerClient.maxRemoteInput else{throw invalid()}
        let b=try Data(contentsOf:source,options:.alwaysMapped)
        let (entries,offset)=try handoffEntries(b)
        for entry in entries where !entry.directory {
            try BlockingIO.checkCancellation()
            guard entry.name.utf8.count<=4096,
                  entry.name.split(separator:"/").allSatisfy({$0.utf8.count<=255 && !$0.utf8.contains(where:{$0<32 || $0==127})}) else{throw invalid()}
            let target=directory.appendingPathComponent(entry.name)
            try fm.createDirectory(at:target.deletingLastPathComponent(),withIntermediateDirectories:true)
            try DiskSaveIO.writeNewFile(target){out in
                try streamEntry(b,entry,offset:offset){try out.write(contentsOf:$0)}
            }
            #if os(iOS)
            if !temporary {try fm.setAttributes([.protectionKey:FileProtectionType.complete],ofItemAtPath:target.path)}
            #endif
        }
    }
    /// Inputs live in a caller-owned staging directory, removed after the
    /// queue has copied each validated file into its private job folder.
    public static func importToDisk(_ source:URL,operation:Operation,limit:Int,staging:URL)throws->[(name:String,url:URL)] {
        let fm=FileManager.default
        let values=try source.resourceValues(forKeys:[.fileSizeKey,.isRegularFileKey,.isSymbolicLinkKey])
        guard values.isRegularFile==true,values.isSymbolicLink != true,let size=values.fileSize,
              size>0,size<=WorkerClient.maxRemoteInput else{throw WorkerError.invalid("Choose a nonempty file or ZIP up to 1 GiB.")}
        let header=try DiskSaveIO.prefix(source,count:4)
        let zip=source.pathExtension.lowercased()=="zip" || header==Data([80,75,3,4])
        if !zip {
            if operation == .encrypt {
                if try isPS5EncryptedImageHeader(DiskSaveIO.prefix(source,count:ps5EncryptedImageHeaderSize)) {
                    throw WorkerError.invalid("This is an encrypted PS5 save. Choose Decrypt or Resign instead of Encrypt.")
                }
                throw WorkerError.invalid("Encrypt requires a complete decrypted save ZIP. For a modded file, replace the matching file in its decrypted save folder in Files, then choose Encrypt decrypted saves.")
            }
            guard size<=limit else{throw WorkerError.invalid("Save exceeds the selected worker input limit or is not a decrypted ZIP.")}
            guard try isPS5EncryptedImageHeader(DiskSaveIO.prefix(source,count:ps5EncryptedImageHeaderSize)) else {
                throw WorkerError.invalid("Expected a raw encrypted PS5 save image.")
            }
            return [(source.lastPathComponent,source)]
        }
        let b=try Data(contentsOf:source,options:.alwaysMapped)
        let (entries,_)=try handoffEntries(b)
        let allFiles=entries.filter{!$0.directory}
        let metadata=allFiles.filter{$0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}
        let extracted=staging.appendingPathComponent("extracted",isDirectory:true)
        try fm.createDirectory(at:extracted,withIntermediateDirectories:false)
        try extractArchive(at:source,to:extracted)
        let files=operation == .encrypt
            ? try decryptedFiles(allFiles){try Data(contentsOf:extracted.appendingPathComponent($0.name))}
            : allFiles
        if operation != .encrypt {
            guard metadata.isEmpty else{throw WorkerError.invalid("This ZIP contains already decrypted saves. Select Encrypt, then Import files.")}
            var result:[(name:String,url:URL)]=[],names=Set<String>()
            for entry in files {
                try BlockingIO.checkCancellation()
                let parts=entry.name.split(separator:"/")
                guard let last=parts.last else{throw invalid()}
                let name=String(last)
                if parts.first=="__MACOSX" || name==".DS_Store" {continue}
                let url=extracted.appendingPathComponent(entry.name)
                let header=try DiskSaveIO.prefix(url,count:ps5EncryptedImageHeaderSize)
                guard entry.size>=ps5EncryptedImageHeaderSize,entry.size<=limit,result.count<512,
                      isPS5EncryptedImageHeader(header),
                      names.insert(name.lowercased()).inserted else{throw WorkerError.invalid("Invalid, duplicate or oversized encrypted save: "+name)}
                result.append((name,url))
            }
            guard !result.isEmpty else{throw WorkerError.invalid("No encrypted PS5 save images found in ZIP.")}
            return result
        }
        guard !metadata.isEmpty,metadata.count<=512 else{throw WorkerError.invalid("No valid decrypted save slots found.")}
        if metadata.count==1,size<=limit,files.allSatisfy({$0.size<=limit}) {
            guard try fromZIP(at:source) != nil else{throw invalid()}
            let originalName=source.lastPathComponent
            let name=source.pathExtension.lowercased()=="zip" ? originalName : originalName+".zip"
            guard !name.isEmpty,name != ".",name != "..",name.utf8.count<=255,
                  !name.contains("/"),!name.contains("\\"),!name.utf8.contains(where:{$0<32 || $0==127}) else {
                throw WorkerError.invalid("Invalid save filename")
            }
            if files.count != allFiles.count {
                let cleaned=staging.appendingPathComponent("cleaned.zip")
                try DiskSaveIO.storedZIP(files.map{(name:$0.name,url:extracted.appendingPathComponent($0.name))},to:cleaned,limit:limit)
                return [(name,cleaned)]
            }
            return [(name,source)]
        }
        let roots=metadata.map{String($0.name.dropLast("sce_sys/param.sfo".count))}.sorted()
        for (i,root) in roots.enumerated() {
            guard !roots.enumerated().contains(where:{$0.offset != i && root.hasPrefix($0.element)}) else{throw invalid()}
        }
        var groups:[String:[Entry]]=[:]
        for file in files {
            guard let root=roots.first(where:{file.name.hasPrefix($0)}) else{throw WorkerError.invalid("File is outside every decrypted save slot: "+file.name)}
            groups[root,default:[]].append(file)
        }
        var result:[(name:String,url:URL)]=[],used=Set<String>()
        for (i,root) in roots.enumerated() {
            let group=groups[root] ?? []
            let names=Set(group.map{String($0.name.dropFirst(root.count))})
            guard names.contains("chives.json"),names.contains("sce_sys/keystone"),names.contains("sce_sys/param.sfo") else{throw invalid()}
            let target=staging.appendingPathComponent("slot-\(i).zip")
            try DiskSaveIO.storedZIP(group.map{(name:String($0.name.dropFirst(root.count)),url:extracted.appendingPathComponent($0.name))},to:target,limit:limit)
            guard try fromZIP(at:target) != nil else{throw invalid()}
            var name=String((root.split(separator:"/").last.map(String.init) ?? "workspace").prefix(48))+".zip"
            if name.utf8.count>255 || !used.insert(name.lowercased()).inserted {
                name="slot-\(i+1)-\(UUID().uuidString).zip";used.insert(name.lowercased())
            }
            result.append((name,target))
        }
        return result
    }
    /// Normalize raw images and encrypted ZIPs into the existing external
    /// restore format. This is a local import, never a worker operation.
    public static func prepareUploadImports(_ source:URL,staging:URL)throws->[(name:String,image:URL,archive:URL)] {
        let entries=try importToDisk(source,operation:.resign,limit:UploadWire.maxImageSize,staging:staging)
        var names=Set<String>(),total:UInt64=0
        return try entries.enumerated().map { index,entry in
            try BlockingIO.checkCancellation()
            let size=try entry.url.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
            guard size>0,UploadWire.supportsImageSize(UInt64(size)),
                  entry.name.lowercased() != "manifest.json",
                  names.insert(entry.name.lowercased()).inserted,
                  UInt64(size)<=512*1024*1024-total else {
                throw WorkerError.invalid("Invalid or oversized encrypted save image.")
            }
            // Exercise the same filename/path checks as the native upload.
            _=try UploadWire.record(entry:0x10000,path:"/user/home/00000001/savedata_prospero/PPSA00000/"+entry.name,size:UInt64(size))
            guard try isPS5EncryptedImageHeader(DiskSaveIO.prefix(entry.url,count:ps5EncryptedImageHeaderSize)) else {
                throw WorkerError.invalid("Invalid returned PS5 image.")
            }
            total+=UInt64(size)
            let archive=staging.appendingPathComponent("upload-image-\(index).zip")
            try DiskSaveIO.storedZIP([(name:entry.name,url:entry.url)],to:archive,limit:WorkerClient.maxRemoteInput)
            return (entry.name,entry.url,archive)
        }
    }
    public static func extractEncryptedResult(at source:URL,to directory:URL,limit:Int)throws->(name:String,url:URL) {
        let b=try Data(contentsOf:source,options:.alwaysMapped)
        let (entries,_)=try handoffEntries(b)
        guard entries.count==1,let entry=entries.first,!entry.directory,!entry.name.contains("/"),
              entry.size>0,entry.size<=limit else{throw WorkerError.invalid("Expected exactly one encrypted image within the supported size limit.")}
        try extractArchive(at:source,to:directory)
        let image=directory.appendingPathComponent(entry.name)
        try validateProcessedImage(DiskSaveIO.prefix(image,count:ps5EncryptedImageHeaderSize))
        return (entry.name,image)
    }
    /// Verify a worker result before it becomes a completed queue item.
    /// The caller owns the private staging directory and removes it afterward.
    public static func validateSingleResult(at source:URL,operation:Operation,staging:URL,expectedTitle:String?=nil)throws->String? {
        try BlockingIO.checkCancellation()
        let extracted=staging.appendingPathComponent("validated",isDirectory:true)
        if operation == .decrypt {
            try SaveWorkspace.extractSingleFolder(from:source,to:extracted)
            let sfo=extracted.appendingPathComponent("sce_sys/param.sfo")
            let length=try sfo.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
            guard length>0,length<=32768 else{throw invalid()}
            let bytes=try Data(contentsOf:sfo)
            if let expectedTitle {
                let (_,title)=try patchRegionSFO(bytes,target:"PPSA00000")
                guard title==expectedTitle else{throw WorkerError.invalid("Result title does not match the downloaded save.")}
            }
            let owner=try sfoOwner(bytes)
            return owner=="0000000000000000" ? nil : owner
        }
        try FileManager.default.createDirectory(at:extracted,withIntermediateDirectories:false)
        _=try extractEncryptedResult(at:source,to:extracted,limit:WorkerClient.maxRemoteInput)
        return nil
    }
    /// Inspect the actual TITLE_ID in a single decrypted ZIP, not its filename.
    public static func archiveTitle(at url:URL)throws->String {
        let size=try url.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard size>0,size<=WorkerClient.maxRemoteInput else{throw invalid()}
        let bytes=try Data(contentsOf:url,options:.alwaysMapped)
        let (entries,offset)=try handoffEntries(bytes)
        let metadata=entries.filter{!$0.directory && $0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}
        guard metadata.count==1,let entry=metadata.first else{throw invalid()}
        let sfo=try entryBytes(bytes,entry,offset:offset,limit:32768)
        return try patchRegionSFO(sfo,target:"PPSA00000").1
    }
    public static func fromZIP(at url:URL)throws->String? {
        let size=try url.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard size>0,size<=WorkerClient.maxRemoteInput else{throw invalid()}
        return try fromZIP(Data(contentsOf:url,options:.alwaysMapped))
    }
    public static func visitArchiveFiles(_ data:Data,write:(String,Data)throws->Void)throws {
        let b=Data(data)
        let ceiling=SaveInputBudget.currentBufferedLimit(ceiling:WorkerClient.maxRemoteInput)
        let (entries,offset)=try handoffEntries(b,ceiling:ceiling)
        for entry in entries where !entry.directory {
            try BlockingIO.checkCancellation()
            guard entry.name.utf8.count<=4096,
                entry.name.split(separator:"/").allSatisfy({$0.utf8.count<=255 && !$0.utf8.contains(where:{$0<32 || $0==127})}) else {throw invalid()}
            try write(entry.name,entryBytes(b,entry,offset:offset,limit:ceiling))
        }
    }
}
