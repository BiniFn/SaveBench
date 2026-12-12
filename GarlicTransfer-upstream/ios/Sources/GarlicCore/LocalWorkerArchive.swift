import Foundation

public enum LocalWorkerArchive {
    public static func parameters(operation:Operation,account:String,targetTitle:String?)throws->[String:Any] {
        var params:[String:Any]=[:]
        if operation == .decrypt {params["include_sce_sys"]=true}
        else {
            guard AccountID.valid(account) else{throw WorkerError.invalid("Invalid PS5 account ID.")}
            params["account_id"]=account.lowercased()
        }
        if let targetTitle {
            guard operation != .decrypt,SaveOwner.validTitle(targetTitle) else{throw WorkerError.invalid("Invalid target title.")}
            params["target_title_id"]=targetTitle
        }
        return params
    }
    public struct OriginalReuseInput:Sendable {
        public let archive:Data
        public let name:String
        public let size:Int
        public func validateResult(_ result:Data)throws {
            let image=try SaveOwner.encryptedImage(result,limit:size)
            guard image.name==name,image.bytes.count==size,image.bytes.first==2,
                  image.bytes.count>=0x808,image.bytes[0x800..<0x808].elementsEqual("pfsSKKey".utf8) else {
                throw WorkerError.invalid("Original-image experiment returned an unexpected save image.")
            }
        }
    }
    private struct OriginalMetadata:Decodable {
        struct PFS:Decodable {
            let version:Int,block_size_bytes:Int,block_count:Int,backup_header_count:Int,fs_ext:Int
        }
        let platform:String,encrypted_name:String,original_image_size_bytes:Int,pfs:PFS
    }
    /// This archive is only passed to the local helper after its explicit
    /// capability check. Never persist it as a normal remote job input.
    public static func originalReuseInput(file:URL,original:URL)throws->OriginalReuseInput {
        let limit=WorkerClient.maxInput
        let name=original.lastPathComponent
        let size=try original.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        let zipSize=try file.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard BatchDecryptPolicy.safeName(name),size>4096,size<limit,
              zipSize>0,zipSize<=limit else{throw WorkerError.invalid("Missing or oversized linked original PS5 image.")}
        let data=try Data(contentsOf:file,options:.mappedIfSafe)
        try SaveOwner.validateEncryptArchive(data)
        var entries:[SaveOwner.HandoffEntry]=[],total=size
        try SaveOwner.visitArchiveFiles(data){path,bytes in
            guard bytes.count<=limit-total else{throw WorkerError.invalid("Original image plus workspace exceeds the local 80 MiB limit.")}
            total+=bytes.count;entries.append(.init(name:path,bytes:bytes))
        }
        guard let sfo=entries.first(where:{$0.name.split(separator:"/").suffix(2).map(String.init)==["sce_sys","param.sfo"]}) else {
            throw WorkerError.invalid("Missing workspace param.sfo.")
        }
        let root=String(sfo.name.dropLast("sce_sys/param.sfo".count))
        guard entries.allSatisfy({$0.name.hasPrefix(root)}) else{throw WorkerError.invalid("Unexpected files outside the original save workspace.")}
        entries=entries.map{.init(name:String($0.name.dropFirst(root.count)),bytes:$0.bytes)}
        let reserved=Set(["ps5image","ps5key","ps5param","ps5param_size"])
        guard !entries.contains(where:{reserved.contains($0.name.split(separator:"/").last?.lowercased() ?? "")}),
              let manifest=entries.first(where:{$0.name=="chives.json"}),
              manifest.bytes.count<=262144,
              let keystone=entries.first(where:{$0.name=="sce_sys/keystone"}),
              [96,1024].contains(keystone.bytes.count) else{throw WorkerError.invalid("Original reuse needs a complete workspace without embedded image or key sidecars.")}
        let metadata=try JSONDecoder().decode(OriginalMetadata.self,from:manifest.bytes)
        let geometry=metadata.pfs
        let (imageSize,overflow)=geometry.block_count.multipliedReportingOverflow(by:geometry.block_size_bytes)
        guard metadata.platform=="PS5",metadata.encrypted_name==name,metadata.original_image_size_bytes==size,
              geometry.version==2,geometry.block_size_bytes==65536,geometry.block_count>0,
              geometry.fs_ext>0,geometry.fs_ext<geometry.block_count,geometry.backup_header_count==1,
              !overflow,imageSize==size else{throw WorkerError.invalid("Linked original does not match the workspace CoW geometry.")}
        let image=try Data(contentsOf:original,options:.mappedIfSafe)
        guard image.count==size,image.first==2,image[0x800..<0x808].elementsEqual("pfsSKKey".utf8) else{throw WorkerError.invalid("Invalid linked original PS5 image.")}
        entries.append(.init(name:"PS5IMAGE",bytes:image))
        return .init(archive:try SaveOwner.storedZIP(entries,limit:limit),name:name,size:size)
    }
    public static func writeInput(file:URL,operation:Operation,to destination:URL)throws {
        let limit=WorkerClient.maxInput
        let size=try file.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard size>0,size<=limit else{throw WorkerError.invalid("Local input exceeds the 80 MiB save limit.")}
        if operation == .encrypt {
            let staging=destination.deletingLastPathComponent().appendingPathComponent(UUID().uuidString,isDirectory:true)
            try SaveOwner.writeStoredArchive(at:file,to:destination,staging:staging,limit:limit)
        } else {
            let prefix=try DiskSaveIO.prefix(file,count:SaveOwner.ps5EncryptedImageHeaderSize)
            guard SaveOwner.isPS5EncryptedImageHeader(prefix) else{throw WorkerError.invalid("Expected a raw encrypted PS5 save image.")}
            try DiskSaveIO.storedZIP([(file.lastPathComponent,file)],to:destination,limit:limit+1024)
        }
    }

    public static func input(file:URL,operation:Operation)throws->Data {
        let limit=WorkerClient.maxInput
        let size=try file.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        guard size>0,size<=limit else{throw WorkerError.invalid("Local input exceeds the 80 MiB save limit.")}
        let data=try Data(contentsOf:file,options:.mappedIfSafe)
        if operation == .encrypt {
            try SaveOwner.validateEncryptArchive(data)
            var entries:[SaveOwner.HandoffEntry]=[],total=0
            try SaveOwner.visitArchiveFiles(data){name,bytes in
                guard bytes.count<=limit-total else{throw WorkerError.invalid("Expanded local input exceeds 80 MiB.")}
                total+=bytes.count;entries.append(.init(name:name,bytes:bytes))
            }
            return try SaveOwner.storedZIP(entries,limit:limit)
        }
        guard SaveOwner.isPS5EncryptedImageHeader(data) else{throw WorkerError.invalid("Expected a raw encrypted PS5 save image.")}
        return try SaveOwner.storedZIP([.init(name:file.lastPathComponent,bytes:data)],limit:limit+1024)
    }
}
