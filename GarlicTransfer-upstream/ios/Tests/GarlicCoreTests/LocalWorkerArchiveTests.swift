import XCTest
@testable import GarlicCore

final class LocalWorkerArchiveTests:XCTestCase {
    func testParameters()throws {
        XCTAssertEqual(try LocalWorkerArchive.parameters(operation:.decrypt,account:"",targetTitle:nil)["include_sce_sys"] as? Bool,true)
        XCTAssertEqual(try LocalWorkerArchive.parameters(operation:.encrypt,account:"0102030405060708",targetTitle:"PPSA12345")["account_id"] as? String,"0102030405060708")
        XCTAssertThrowsError(try LocalWorkerArchive.parameters(operation:.resign,account:"bad",targetTitle:nil))
        XCTAssertThrowsError(try LocalWorkerArchive.parameters(operation:.decrypt,account:"",targetTitle:"PPSA12345"))
        XCTAssertTrue(QueueRecovery.canRemoveLocally(phase:"local-interrupted",hasOutput:false,hasDependents:false))
        XCTAssertFalse(QueueRecovery.isUnconfirmed(phase:"local-interrupted",hasJob:false))
    }
    func testRawImagePackaging()throws {
        let folder=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? FileManager.default.removeItem(at:folder)}
        let file=folder.appendingPathComponent("save")
        var image=Data(repeating:0,count:4096)
        image.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        try image.write(to:file)
        let zip=try LocalWorkerArchive.input(file:file,operation:.resign)
        XCTAssertEqual(try SaveOwner.encryptedImage(zip,limit:8192).bytes,image)
        let staged=folder.appendingPathComponent("staged.zip")
        try LocalWorkerArchive.writeInput(file:file,operation:.resign,to:staged)
        XCTAssertEqual(try Data(contentsOf:staged),zip)
        XCTAssertEqual(try Data(contentsOf:file),image)
    }

    func testDiskWorkspaceRepackingMatchesStoredWorkerFormat()throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        var metadata=Data([0,80,83,70])
        for value:UInt32 in [0x101,36,48,1] {metadata.append(DownloadWire.le32(value))}
        metadata.append(contentsOf:[0,0,4,0])
        for value:UInt32 in [8,8,0] {metadata.append(DownloadWire.le32(value))}
        metadata.append(Data("ACCOUNT_ID".utf8));metadata.append(contentsOf:[0,0,1,2,3,4,5,6,7,8])
        let zip=try SaveOwner.storedZIP([.init(name:"slot/sce_sys/param.sfo",bytes:metadata),.init(name:"slot/data.bin",bytes:Data(repeating:1,count:70000))],limit:100000)
        let source=root.appendingPathComponent("source.zip"),result=root.appendingPathComponent("result.zip")
        try zip.write(to:source)
        try LocalWorkerArchive.writeInput(file:source,operation:.encrypt,to:result)
        XCTAssertEqual(try Data(contentsOf:result),try LocalWorkerArchive.input(file:source,operation:.encrypt))
        XCTAssertEqual(try Data(contentsOf:source),zip)
    }

    func testOriginalReuseRequiresMatchingImageAndNoEmbeddedSidecars()throws {
        let folder=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? FileManager.default.removeItem(at:folder)}
        let original=folder.appendingPathComponent("sdimg_slot")
        var image=Data(repeating:0,count:4*65536)
        image[0]=2;image.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        try image.write(to:original)
        var sfo=Data([0,80,83,70])
        func put(_ value:UInt32,_ count:Int){for i in 0..<count{sfo.append(UInt8(truncatingIfNeeded:value >> (8*i)))}}
        put(0x101,4);put(36,4);put(48,4);put(1,4)
        put(0,2);put(4,2);put(8,4);put(8,4);put(0,4)
        sfo.append(contentsOf:"ACCOUNT_ID".utf8);sfo.append(contentsOf:[0,0,1,2,3,4,5,6,7,8])
        let json=try JSONSerialization.data(withJSONObject:["platform":"PS5","encrypted_name":"sdimg_slot","original_image_size_bytes":image.count,"pfs":["version":2,"block_size_bytes":65536,"block_count":4,"backup_header_count":1,"fs_ext":2]])
        let entries:[SaveOwner.HandoffEntry]=[
            .init(name:"slot/sce_sys/param.sfo",bytes:sfo),
            .init(name:"slot/sce_sys/keystone",bytes:Data(repeating:1,count:96)),
            .init(name:"slot/chives.json",bytes:json),
            .init(name:"slot/game.dat",bytes:Data([1,2,3]))
        ]
        let workspace=folder.appendingPathComponent("workspace.zip")
        try SaveOwner.storedZIP(entries,limit:65536).write(to:workspace)
        let prepared=try LocalWorkerArchive.originalReuseInput(file:workspace,original:original)
        XCTAssertEqual(prepared.name,"sdimg_slot")
        var contents:[String:Data]=[:]
        try SaveOwner.visitArchiveFiles(prepared.archive){contents[$0]=$1}
        XCTAssertEqual(contents["PS5IMAGE"],image)
        XCTAssertEqual(contents["game.dat"],Data([1,2,3]))
        let valid=try SaveOwner.storedZIP([.init(name:prepared.name,bytes:image)],limit:image.count+1024)
        XCTAssertNoThrow(try prepared.validateResult(valid))
        let wrong=try SaveOwner.storedZIP([.init(name:"sdimg_wrong",bytes:image)],limit:image.count+1024)
        XCTAssertThrowsError(try prepared.validateResult(wrong))
        try SaveOwner.storedZIP(entries+[.init(name:"slot/PS5KEY",bytes:Data([1]))],limit:65536).write(to:workspace)
        XCTAssertThrowsError(try LocalWorkerArchive.originalReuseInput(file:workspace,original:original))
    }
}
