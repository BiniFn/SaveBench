import Foundation
import GarlicCore

// The console supplies this catalogue during an approved read-only browse.
// Keep it private, keyed by the verified console identity, not the display name.
enum ConsoleUploadContext {
    static func folder(root:URL,host:String)throws->URL {
        let host=host.lowercased()
        guard host.utf8.count==12,PairingWire.hexBytes(host)?.count==6 else {throw WorkerError.invalid("Invalid console identity")}
        return root.appendingPathComponent("UploadContext",isDirectory:true).appendingPathComponent(host,isDirectory:true)
    }
    // Cheap readiness check only. Full decoding and validation still run
    // during upload preparation, off the transfer path's UI checks.
    static func isAvailable(root:URL,host:String)->Bool {
        guard let folder=try? folder(root:root,host:host),
              let values=try? folder.appendingPathComponent("context.json").resourceValues(forKeys:[.isRegularFileKey,.isSymbolicLinkKey,.fileSizeKey]),
              values.isRegularFile==true,values.isSymbolicLink != true,
              let size=values.fileSize,size>0,size<=90*1024*1024 else{return false}
        return true
    }
    static func persist(root:URL,host:String,metadata:URL,regions:[String:Data])throws {
        let folder=try folder(root:root,host:host)
        let fm=FileManager.default
        try fm.createDirectory(at:folder,withIntermediateDirectories:true,attributes:[.protectionKey:FileProtectionType.complete])
        let bytes=try Data(contentsOf:metadata)
        guard bytes.count<=64*1024*1024,bytes.starts(with:Data("SQLite format 3\0".utf8)) else{throw WorkerError.invalid("Invalid original console catalogue")}
        // A single atomically replaced context prevents mixing catalogue and
        // registry data from two different browse sessions.
        let context=Context(metadata:bytes,regions:regions)
        let encoded=try JSONEncoder().encode(context)
        guard encoded.count<=90*1024*1024 else{throw WorkerError.invalid("PS5 catalogue exceeds the local metadata storage limit.")}
        try encoded.write(to:folder.appendingPathComponent("context.json"),options:[.atomic,.completeFileProtection])
    }
    struct Context:Codable,Sendable {
        let metadata:Data
        let regions:[String:Data]
    }
    static func load(root:URL,host:String,deviceName:String="device")throws->Context {
        let url=try folder(root:root,host:host).appendingPathComponent("context.json")
        let size:Int
        let data:Data
        do {
            size=try url.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
            guard size>0,size<=90*1024*1024 else{throw WorkerError.invalid("Saved PS5 metadata is empty or oversized. Refresh the selected PS5 catalogue before uploading.")}
            data=try Data(contentsOf:url,options:.mappedIfSafe)
        } catch let error as WorkerError {throw error}
        catch {
            let e=error as NSError
            if e.domain==NSCocoaErrorDomain && [NSFileNoSuchFileError,NSFileReadNoSuchFileError].contains(e.code) {
                throw WorkerError.invalid("No saved catalogue for the selected PS5. Check the destination console or browse its save list and finish the session. Existing encrypted saves are kept.")
            }
            throw WorkerError.invalid(DeviceCopy.text("Saved PS5 metadata is inaccessible. Unlock this device and retry. If it remains unavailable, refresh the selected PS5 catalogue.",device:deviceName))
        }
        guard data.count==size else{throw WorkerError.invalid("Saved PS5 metadata changed while reading. Refresh the selected PS5 catalogue.")}
        let value:Context
        do {value=try JSONDecoder().decode(Context.self,from:data)}
        catch {throw WorkerError.invalid("Saved PS5 metadata could not be decoded. Refresh the selected PS5 catalogue.")}
        guard value.metadata.count<=64*1024*1024,value.metadata.starts(with:Data("SQLite format 3\0".utf8)) else{throw WorkerError.invalid("Cached console catalogue is invalid. Refresh the selected PS5 catalogue.")}
        return value
    }
}
