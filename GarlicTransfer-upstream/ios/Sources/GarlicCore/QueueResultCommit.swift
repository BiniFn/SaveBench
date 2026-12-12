import Foundation

/// Stage immutable results before atomically committing the queue references.
/// The previous checkpoint and everything it references remain usable if the app stops.
public enum QueueResultCommit {
    public struct ResultFile {
        public let id:UUID
        public let source:URL
        public let operation:Operation
        public let regionTitle:String?
        public let label:String

        public init(id:UUID,source:URL,operation:Operation,regionTitle:String?=nil,label:String="") {
            self.id=id;self.source=source;self.operation=operation;self.regionTitle=regionTitle;self.label=label
        }
    }

    public static func commit(_ files:[ResultFile],in root:URL,checkpoint:([UUID:String])throws->Void)throws {
        let fm=FileManager.default
        let generation=".queue-result-"+UUID().uuidString
        var paths:[UUID:String]=[:],folders:[URL]=[]
        var checkpointStarted=false
        defer {
            // After the checkpoint write starts, leave every generation intact.
            // A recovered checkpoint may already reference this one.
            if !checkpointStarted {for folder in folders {try? fm.removeItem(at:folder)}}
        }
        for file in files {
            try Task.checkCancellation()
            let filename=file.regionTitle.flatMap{SaveGameGrouping.regionResultFilename(label:file.label,target:$0,operation:file.operation)} ?? ("result-"+file.operation.rawValue+".zip")
            let relative=file.id.uuidString+"/"+generation+"/"+filename
            let destination=root.appendingPathComponent(relative)
            let folder=destination.deletingLastPathComponent()
            try fm.createDirectory(at:folder,withIntermediateDirectories:false)
            folders.append(folder)
            let handle=try FileHandle(forWritingTo:file.source)
            do {try handle.synchronize();try handle.close()}
            catch {try? handle.close();throw error}
            try fm.moveItem(at:file.source,to:destination)
            paths[file.id]=relative
        }
        try Task.checkCancellation()
        checkpointStarted=true
        try checkpoint(paths)
    }

    /// Only remove generated directories after the persisted checkpoint is readable.
    public static func removeUnreferenced(in root:URL,ids:[UUID],outputs:Set<String>) {
        let fm=FileManager.default
        let prefix=".queue-result-"
        let keys:Set<URLResourceKey>=[.isDirectoryKey,.isSymbolicLinkKey]
        let referenced=Set(outputs.map{root.appendingPathComponent($0).deletingLastPathComponent().standardizedFileURL.path})
        for id in ids {
            let job=root.appendingPathComponent(id.uuidString)
            guard let folders=try? fm.contentsOfDirectory(at:job,includingPropertiesForKeys:Array(keys)) else{continue}
            for folder in folders where folder.lastPathComponent.hasPrefix(prefix) {
                guard UUID(uuidString:String(folder.lastPathComponent.dropFirst(prefix.count))) != nil,
                      let values=try? folder.resourceValues(forKeys:keys),values.isDirectory==true,values.isSymbolicLink != true,
                      !referenced.contains(folder.standardizedFileURL.path) else{continue}
                try? fm.removeItem(at:folder)
            }
        }
    }
}
