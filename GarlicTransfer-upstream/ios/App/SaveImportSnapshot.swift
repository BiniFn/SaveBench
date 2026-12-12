import Foundation
import GarlicCore

/// Copy a fresh provider item while the caller retains security-scoped access.
/// The snapshot belongs only to this import and is removed with its staging.
enum SaveImportSnapshot {
    nonisolated static func copy(_ source:URL,into staging:URL)throws->URL {
        let fm=FileManager.default
        let name=source.lastPathComponent
        guard !name.isEmpty,name != ".",name != "..",!name.contains("/"),!name.contains("\\"),name.utf8.count<=255 else {
            throw WorkerError.invalid("Invalid save filename")
        }
        let folder=staging.appendingPathComponent("input",isDirectory:true)
        try fm.createDirectory(at:folder,withIntermediateDirectories:false)
        let target=folder.appendingPathComponent(name)
        func copyFresh(_ current:URL)throws {
            try Task.checkCancellation()
            let fresh=URL(fileURLWithPath:current.path)
            let values=try fresh.resourceValues(forKeys:[.isRegularFileKey,.isSymbolicLinkKey,.fileSizeKey])
            guard values.isRegularFile==true,values.isSymbolicLink != true,let size=values.fileSize,size>0,size<=WorkerClient.maxRemoteInput else {
                throw WorkerError.invalid("Choose a nonempty file or ZIP up to 1 GiB.")
            }
            try fm.copyItem(at:fresh,to:target)
            try fm.setAttributes([.protectionKey:FileProtectionType.completeUntilFirstUserAuthentication],ofItemAtPath:target.path)
            guard try target.resourceValues(forKeys:[.fileSizeKey]).fileSize==size else {
                throw WorkerError.invalid("The selected file changed during import. Select it again.")
            }
        }
        // Files picked as copies and app-owned Imports/Exports are already
        // local. Do not ask a provider to resolve a temporary or stale URL.
        let home=URL(fileURLWithPath:NSHomeDirectory(),isDirectory:true).resolvingSymlinksInPath().path
        let resolvedParent=source.deletingLastPathComponent().resolvingSymlinksInPath().path
        if resolvedParent==home || resolvedParent.hasPrefix(home+"/") {
            try copyFresh(source)
        } else {
            // Preserve coordinated access for genuine external provider URLs.
            let coordinator=NSFileCoordinator(filePresenter:nil)
            var coordinationError:NSError?
            var copyError:Error?
            coordinator.coordinate(readingItemAt:source,options:[],error:&coordinationError) { current in
                do {try copyFresh(current)} catch {copyError=error}
            }
            if let coordinationError {throw coordinationError}
            if let copyError {throw copyError}
        }
        guard fm.fileExists(atPath:target.path) else {throw WorkerError.invalid("The selected file is unavailable. Select it again in Files.")}
        return target
    }
}
