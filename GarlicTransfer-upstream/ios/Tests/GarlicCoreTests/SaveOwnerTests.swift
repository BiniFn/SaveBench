import XCTest
@testable import GarlicCore

final class SaveOwnerTests:XCTestCase {
    private func sfo(_ owner:[UInt8]) -> Data {
        var b = Data([0,80,83,70])
        func put(_ v:UInt32,_ n:Int) { for i in 0..<n { b.append(UInt8(truncatingIfNeeded:v >> (8*i))) } }
        put(0x101,4); put(36,4); put(48,4); put(1,4)
        put(0,2); put(4,2); put(8,4); put(8,4); put(0,4)
        b.append(contentsOf:Array("ACCOUNT_ID".utf8)); b.append(contentsOf:[0,0]); b.append(contentsOf:owner)
        return b
    }
    private func zip(_ entries:[(String,Data)]) -> Data {
        var b = Data(), central = Data()
        func le(_ v:UInt32,_ n:Int)->Data { Data((0..<n).map{UInt8(truncatingIfNeeded:v >> (8*$0))}) }
        func crc(_ d:Data)->UInt32 {
            var c:UInt32=0xffffffff
            for byte in d { c ^= UInt32(byte); for _ in 0..<8 { c = (c >> 1) ^ ((c & 1) == 1 ? 0xedb88320 : 0) } }
            return ~c
        }
        for (name,data) in entries {
            let n=Data(name.utf8), off=UInt32(b.count), size=UInt32(data.count), check=crc(data)
            b.append(le(0x04034b50,4))
            b.append(le(20,2))
            b.append(Data(repeating:0,count:8))
            b.append(le(check,4))
            b.append(le(size,4))
            b.append(le(size,4))
            b.append(le(UInt32(n.count),2))
            b.append(le(0,2))
            b.append(n)
            b.append(data)
            central.append(le(0x02014b50,4))
            central.append(le(20,2))
            central.append(le(20,2))
            central.append(Data(repeating:0,count:8))
            central.append(le(check,4))
            central.append(le(size,4))
            central.append(le(size,4))
            central.append(le(UInt32(n.count),2))
            central.append(Data(repeating:0,count:12))
            central.append(le(off,4))
            central.append(n)
        }
        let offset=UInt32(b.count)
        b += central
        b.append(le(0x06054b50,4))
        b.append(Data(repeating:0,count:4))
        b.append(le(UInt32(entries.count),2))
        b.append(le(UInt32(entries.count),2))
        b.append(le(UInt32(central.count),4))
        b.append(le(offset,4))
        b.append(le(0,2))
        return b
    }
    func testExactBytes() throws {
        XCTAssertEqual(try SaveOwner.fromSFO(sfo([0x01,0x23,0x45,0x67,0x89,0xab,0xcd,0xef])),"0123456789abcdef")
    }
    func testMalformedAndZero() {
        XCTAssertThrowsError(try SaveOwner.fromSFO(Data([0])))
        XCTAssertThrowsError(try SaveOwner.fromSFO(sfo(Array(repeating:0,count:8))))
    }
    func testZIPAndMissing() throws {
        let source=sfo([1,2,3,4,5,6,7,8])
        XCTAssertEqual(try SaveOwner.fromZIP(zip([("DATA/sce_sys/param.sfo",source)])),"0102030405060708")
        XCTAssertNil(try SaveOwner.fromZIP(zip([("game.dat",Data([1]))])))
    }
    func testRejectConflictingAndTraversal() {
        let first=sfo([1,2,3,4,5,6,7,8]), other=sfo([8,7,6,5,4,3,2,1])
        XCTAssertThrowsError(try SaveOwner.fromZIP(zip([("a/sce_sys/param.sfo",first),("b/sce_sys/param.sfo",other)])))
        XCTAssertThrowsError(try SaveOwner.fromZIP(zip([("../sce_sys/param.sfo",first)])))
    }

    func testSingleSaveHandoff() throws {
        let metadata = sfo([1,2,3,4,5,6,7,8])
        let archive = zip([("save/sce_sys/param.sfo",metadata),("save/game.dat",Data([7,8,9]))])
        XCTAssertNoThrow(try SaveOwner.validateEncryptArchive(archive))
        XCTAssertThrowsError(try SaveOwner.validateEncryptArchive(zip([("a/sce_sys/param.sfo",metadata),("b/sce_sys/param.sfo",metadata)])))
        XCTAssertThrowsError(try SaveOwner.validateEncryptArchive(zip([("a/sce_sys/param.sfo",metadata),("../escape",Data([1]))])))
    }
    func testRawImageHandoff() throws {
        let bytes = Data([1,2,3,4,5])
        let image = try SaveOwner.encryptedImage(zip([("save.bin",bytes)]),limit:16)
        XCTAssertEqual(image.name,"save.bin")
        XCTAssertEqual(image.bytes,bytes)
        XCTAssertThrowsError(try SaveOwner.encryptedImage(zip([("save.bin",bytes)]),limit:4))
        XCTAssertThrowsError(try SaveOwner.encryptedImage(zip([("save.bin",bytes),("second.bin",bytes)]),limit:16))
        XCTAssertThrowsError(try SaveOwner.encryptedImage(zip([("../save.bin",bytes)]),limit:16))
    }
    func testRestoreImageValidatesPS5HeaderWithoutChangingGenericZIPReader() throws {
        var bytes=Data(repeating:0,count:8192)
        bytes[0]=2
        bytes.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        XCTAssertEqual(try SaveOwner.encryptedRestoreImage(zip([("save.bin",bytes)]),limit:8192).bytes,bytes)
        bytes[0]=0
        XCTAssertEqual(try SaveOwner.encryptedRestoreImage(zip([("save.bin",bytes)]),limit:8192).bytes,bytes)
        bytes[0]=1
        XCTAssertThrowsError(try SaveOwner.encryptedRestoreImage(zip([("save.bin",bytes)]),limit:8192))
        bytes[0]=2
        XCTAssertThrowsError(try SaveOwner.encryptedRestoreImage(zip([("save.bin",Data(bytes.prefix(0x808)))]),limit:8192))
        bytes[0x807]=0
        let invalid=zip([("save.bin",bytes)])
        XCTAssertThrowsError(try SaveOwner.encryptedRestoreImage(invalid,limit:8192))
        XCTAssertEqual(try SaveOwner.encryptedImage(invalid,limit:8192).bytes,bytes)
    }
    func testSingleWorkerDecryptRequiresCompleteWorkspaceAndReadableSFO() throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        let source=root.appendingPathComponent("result.zip")
        let required=[("slot/chives.json",Data("{}".utf8)),("slot/sce_sys/keystone",Data(repeating:1,count:96))]
        func validate(_ entries:[(String,Data)])throws->String? {
            let archive=zip(entries)
            try archive.write(to:source)
            let staging=root.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try fm.createDirectory(at:staging,withIntermediateDirectories:false)
            defer{XCTAssertEqual(try? Data(contentsOf:source),archive)}
            return try SaveOwner.validateSingleResult(at:source,operation:.decrypt,staging:staging)
        }
        let owner=("slot/sce_sys/param.sfo",sfo([1,2,3,4,5,6,7,8]))
        XCTAssertEqual(try validate(required+[owner]),"0102030405060708")
        XCTAssertNil(try validate(required+[("slot/sce_sys/param.sfo",sfo(Array(repeating:0,count:8)))]))
        XCTAssertThrowsError(try validate([owner]))
        XCTAssertThrowsError(try validate(required+[("slot/sce_sys/param.sfo",Data([1]))]))
        XCTAssertThrowsError(try validate(required+[owner,("unrelated.bin",Data([1]))]))
    }
    func testSingleWorkerEncryptedResultRejectsInvalidImageOrCRC() throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        let source=root.appendingPathComponent("result.zip")
        func validate(_ archive:Data)throws {
            try archive.write(to:source)
            let staging=root.appendingPathComponent(UUID().uuidString,isDirectory:true)
            try fm.createDirectory(at:staging,withIntermediateDirectories:false)
            _=try SaveOwner.validateSingleResult(at:source,operation:.encrypt,staging:staging)
        }
        var image=Data(repeating:0,count:8192)
        image[0]=2
        image.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        var archive=zip([("save.bin",image)])
        XCTAssertNoThrow(try validate(archive))
        archive[30+"save.bin".utf8.count+100] ^= 1
        XCTAssertThrowsError(try validate(archive))
        image[0]=1
        XCTAssertThrowsError(try validate(zip([("save.bin",image)])))
        XCTAssertThrowsError(try validate(zip([("save.bin",Data([2]))])))
    }
    private func encryptionBatchSFO(_ title:String)->Data {
        var b=Data([0,80,83,70])
        func put(_ value:UInt32,_ count:Int) {
            for i in 0..<count {b.append(UInt8(truncatingIfNeeded:value >> (8*i)))}
        }
        put(0x101,4);put(36,4);put(48,4);put(1,4)
        put(0,2);put(0x0204,2);put(10,4);put(10,4);put(0,4)
        b.append(contentsOf:"TITLE_ID".utf8);b.append(Data(repeating:0,count:4))
        b.append(contentsOf:title.utf8);b.append(0)
        return b
    }
    func testArchiveTitleUsesMetadataNotFilename()throws {
        let folder=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? FileManager.default.removeItem(at:folder)}
        let file=folder.appendingPathComponent("PPSA99999.zip")
        try zip([("slot/sce_sys/param.sfo",encryptionBatchSFO("PPSA01284"))]).write(to:file)
        XCTAssertEqual(try SaveOwner.archiveTitle(at:file),"PPSA01284")
        try zip([("a/sce_sys/param.sfo",encryptionBatchSFO("PPSA01284")),("b/sce_sys/param.sfo",encryptionBatchSFO("PPSA01285"))]).write(to:file)
        XCTAssertThrowsError(try SaveOwner.archiveTitle(at:file))
        try zip([("sdimg_slot",Data([1,2,3]))]).write(to:file)
        XCTAssertThrowsError(try SaveOwner.archiveTitle(at:file))
    }
    func testEncryptionBatchPreservesNamedRootsAndRejectsIncompatiblePeers()throws {
        let fm=FileManager.default
        let folder=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? fm.removeItem(at:folder)}
        let stage=folder.appendingPathComponent("stage",isDirectory:true)
        try fm.createDirectory(at:stage,withIntermediateDirectories:true)
        func source(_ name:String,title:String,byte:UInt8,size:Int=8192)throws->(id:UUID,url:URL) {
            let id=UUID()
            let url=folder.appendingPathComponent(id.uuidString+".zip")
            let metadata=try JSONSerialization.data(withJSONObject:["schema_version":1,"platform":"PS5","encrypted_name":name,"original_image_size_bytes":size])
            let archive=try SaveOwner.storedZIP([
                .init(name:"sce_sys/param.sfo",bytes:encryptionBatchSFO(title)),
                .init(name:"sce_sys/keystone",bytes:Data([1])),
                .init(name:"chives.json",bytes:metadata),
                .init(name:"save.dat",bytes:Data([byte]))
            ],limit:65536)
            try archive.write(to:url)
            return (id,url)
        }
        let first=try source("sdimg_slotA",title:"PPSA01547",byte:1)
        let second=try source("sdimg_slotB",title:"PPSA01547",byte:2)
        let duplicate=try source("sdimg_slotA",title:"PPSA01547",byte:3)
        let differentGame=try source("sdimg_slotC",title:"PPSA00001",byte:4)
        let oversized=try source("sdimg_slotD",title:"PPSA01547",byte:5,size:65536)
        let target=folder.appendingPathComponent("batch.zip")
        let expected=try SaveWorkspace.prepareEncryptionBatch([first,duplicate,differentGame,second,oversized],in:stage,to:target,limit:65536)
        XCTAssertEqual(expected,[first.id:.init(name:"sdimg_slotA",size:8192),second.id:.init(name:"sdimg_slotB",size:8192)])
        let result=folder.appendingPathComponent("result",isDirectory:true)
        try fm.createDirectory(at:result,withIntermediateDirectories:true)
        try SaveOwner.extractArchive(at:target,to:result)
        XCTAssertEqual(try SaveWorkspace.roots(result).map(\.lastPathComponent),["sdimg_slotA","sdimg_slotB"])
        XCTAssertEqual(try Data(contentsOf:result.appendingPathComponent("sdimg_slotA/save.dat")),Data([1]))
        XCTAssertEqual(try Data(contentsOf:result.appendingPathComponent("sdimg_slotB/save.dat")),Data([2]))
        XCTAssertThrowsError(try BatchDecryptPolicy.validateReturnedNames(expected:expected.values.map(\.name),actual:["sdimg_slotA"]))
        XCTAssertNoThrow(try BatchDecryptPolicy.validateReturnedNames(expected:expected.values.map(\.name),actual:["sdimg_slotB","sdimg_slotA"]))
        let largeStage=folder.appendingPathComponent("twenty-stage",isDirectory:true)
        try fm.createDirectory(at:largeStage,withIntermediateDirectories:true)
        let largeTarget=folder.appendingPathComponent("twenty.zip")
        let twentyOne=try (0..<21).map { index in
            try source("sdimg_test"+String(index),title:"PPSA01547",byte:UInt8(index))
        }
        let twenty=try SaveWorkspace.prepareEncryptionBatch(twentyOne,in:largeStage,to:largeTarget,limit:128*1024*1024)
        XCTAssertEqual(Set(twenty.keys),Set(twentyOne.prefix(20).map{$0.id}))
        XCTAssertEqual(BatchDecryptPolicy.maxCount,20)
        XCTAssertEqual(EncryptionQueueGrouping.maxCount,20)
        let largeResult=folder.appendingPathComponent("twenty-result",isDirectory:true)
        try fm.createDirectory(at:largeResult,withIntermediateDirectories:true)
        try SaveOwner.extractArchive(at:largeTarget,to:largeResult)
        XCTAssertEqual(Set(try SaveWorkspace.roots(largeResult).map(\.lastPathComponent)),Set(twenty.values.map(\.name)))
    }

    func testEncryptImportExplainsStandaloneModdedPayload()throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        let input=root.appendingPathComponent("SARC0000")
        let payload=Data("JSAV example modified payload".utf8)
        try payload.write(to:input)
        XCTAssertThrowsError(try SaveOwner.importToDisk(input,operation:.encrypt,limit:65536,staging:root)) {error in
            XCTAssertEqual(error.localizedDescription,"Encrypt requires a complete decrypted save ZIP. For a modded file, replace the matching file in its decrypted save folder in Files, then choose Encrypt decrypted saves.")
        }
        XCTAssertEqual(try Data(contentsOf:input),payload)
        XCTAssertThrowsError(try SaveOwner.importToDisk(input,operation:.decrypt,limit:65536,staging:root))
        var image=Data(repeating:0,count:8192)
        image[0]=2
        image.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        try image.write(to:input)
        XCTAssertThrowsError(try SaveOwner.importToDisk(input,operation:.encrypt,limit:65536,staging:root)) {error in
            XCTAssertEqual(error.localizedDescription,"This is an encrypted PS5 save. Choose Decrypt or Resign instead of Encrypt.")
        }
        XCTAssertEqual(try SaveOwner.importToDisk(input,operation:.decrypt,limit:65536,staging:root).first?.url,input)
        XCTAssertEqual(try Data(contentsOf:input),image)
    }
    func testDirectUploadImportPreservesImagesAndRejectsInvalidInputs()throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:true)
        defer{try? fm.removeItem(at:root)}
        var image=Data(repeating:0,count:8192)
        image[0]=2
        image.replaceSubrange(0x800..<0x808,with:"pfsSKKey".utf8)
        let cases:[(String,Data,[String])]=[
            ("save.bin",image,["save.bin"]),
            ("batch.zip",zip([("a/one.bin",image),("b/two.bin",image)]),["one.bin","two.bin"]),
            ("bad.zip",zip([("save.bin",Data([1]))]),[]),
            ("decrypted.zip",zip([("sce_sys/param.sfo",sfo([1,2,3,4,5,6,7,8]))]),[]),
            ("reserved.zip",zip([("manifest.json",image)]),[])]
        for (index,value) in cases.enumerated() {
            let (name,bytes,expected)=value
            let source=root.appendingPathComponent(name),stage=root.appendingPathComponent("stage-\(index)")
            try bytes.write(to:source)
            try fm.createDirectory(at:stage,withIntermediateDirectories:false)
            if expected.isEmpty {
                XCTAssertThrowsError(try SaveOwner.prepareUploadImports(source,staging:stage))
            } else {
                let imports=try SaveOwner.prepareUploadImports(source,staging:stage)
                XCTAssertEqual(imports.map(\.name).sorted(),expected.sorted())
                for imported in imports {
                    let restored=try SaveOwner.encryptedRestoreImage(Data(contentsOf:imported.archive),limit:UploadWire.maxImageSize)
                    XCTAssertEqual(restored.name,imported.name)
                    XCTAssertEqual(restored.bytes,image)
                }
            }
            XCTAssertEqual(try Data(contentsOf:source),bytes)
        }
    }
    func testDiskImportPreservesSingleZIPNameAndContents()throws {
        let fm=FileManager.default
        let folder=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? fm.removeItem(at:folder)}
        let metadata=sfo([1,2,3,4,5,6,7,8])
        let entries:[(String,Data)]=[("SaveSlot/sce_sys/param.sfo",metadata),("SaveSlot/game.dat",Data([7,8,9]))]
        let sidecar=Data([0,5,22,7]+Array(repeating:UInt8(0),count:22))
        for (index,withSidecar) in [false,true].enumerated() {
            let input=folder.appendingPathComponent(index==0 ? "My Original Save.ZIP" : "Another Save.zip")
            let archive=zip(withSidecar ? entries+[("__MACOSX/SaveSlot/sce_sys/._param.sfo",sidecar)] : entries)
            try archive.write(to:input)
            let stage=folder.appendingPathComponent("stage-"+String(index),isDirectory:true)
            try fm.createDirectory(at:stage,withIntermediateDirectories:false)
            let imported=try SaveOwner.importToDisk(input,operation:.encrypt,limit:65536,staging:stage)
            XCTAssertEqual(imported.map(\.name),[input.lastPathComponent])
            let output=try Data(contentsOf:XCTUnwrap(imported.first).url)
            if !withSidecar {XCTAssertEqual(output,archive)}
            var files:[String:Data]=[:]
            try SaveOwner.visitArchiveFiles(output){files[$0]=$1}
            XCTAssertEqual(files,Dictionary(uniqueKeysWithValues:entries))
        }
    }
    func testCombinedDecryptedWorkspaceImport()throws {
        let metadata=sfo([1,2,3,4,5,6,7,8])
        var entries:[SaveOwner.HandoffEntry]=[]
        for (slot,byte) in [("slotA",UInt8(1)),("slotB",UInt8(2))] {
            entries += [
                .init(name:slot+"/sce_sys/param.sfo",bytes:metadata),
                .init(name:slot+"/sce_sys/keystone",bytes:Data([byte])),
                .init(name:slot+"/chives.json",bytes:Data("{}".utf8)),
                .init(name:slot+"/save.dat",bytes:Data([byte]))
            ]
        }
        let archive=try SaveOwner.storedZIP(entries,limit:65536)
        let imported=try SaveOwner.importDecryptedArchives(archive,limit:65536)
        XCTAssertEqual(imported.map(\.name),["slotA.zip","slotB.zip"])
        for (index,entry) in imported.enumerated() {
            XCTAssertEqual(try SaveOwner.fromZIP(entry.bytes),"0102030405060708")
            var files:[String:Data]=[:]
            try SaveOwner.visitArchiveFiles(entry.bytes){files[$0]=$1}
            XCTAssertEqual(files["save.dat"],Data([UInt8(index+1)]))
            XCTAssertEqual(files.count,4)
        }
        XCTAssertThrowsError(try SaveOwner.importEncryptedImages(archive,limit:65536))
        let loose=try SaveOwner.storedZIP(entries+[.init(name:"loose.dat",bytes:Data([1]))],limit:65536)
        XCTAssertThrowsError(try SaveOwner.importDecryptedArchives(loose,limit:65536))
        let incomplete=try SaveOwner.storedZIP(entries.filter{$0.name != "slotB/chives.json"},limit:65536)
        XCTAssertThrowsError(try SaveOwner.importDecryptedArchives(incomplete,limit:65536))
        XCTAssertThrowsError(try SaveOwner.importDecryptedArchives(archive,limit:32))
        let single=try SaveOwner.storedZIP(Array(entries.prefix(4)),limit:65536)
        XCTAssertEqual(try SaveOwner.importDecryptedArchives(single,limit:65536).first?.bytes,single)
    }

    func testAppleDoubleMetadataInDecryptedImports()throws {
        let metadata=sfo([1,2,3,4,5,6,7,8])
        let sidecar=Data([0,5,22,7]+Array(repeating:UInt8(0),count:22))
        var entries:[(String,Data)]=[]
        for slot in ["batch/slotA/slotA","batch/slotB/slotB"] {
            entries += [(slot+"/sce_sys/param.sfo",metadata),
                        (slot+"/sce_sys/keystone",Data([1])),
                        (slot+"/chives.json",Data("{}".utf8)),
                        (slot+"/save.dat",Data([9])),
                        ("__MACOSX/"+slot+"/sce_sys/._param.sfo",sidecar)]
        }
        let archive=zip(entries)
        let imported=try SaveOwner.importDecryptedArchives(archive,limit:65536)
        XCTAssertEqual(imported.map(\.name),["slotA.zip","slotB.zip"])
        let fm=FileManager.default
        let folder=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:folder,withIntermediateDirectories:true)
        defer{try? fm.removeItem(at:folder)}
        let source=folder.appendingPathComponent("input.zip")
        try archive.write(to:source)
        let stage=folder.appendingPathComponent("stage",isDirectory:true)
        try fm.createDirectory(at:stage,withIntermediateDirectories:true)
        let disk=try SaveOwner.importToDisk(source,operation:.encrypt,limit:65536,staging:stage)
        XCTAssertEqual(disk.map(\.name),["slotA.zip","slotB.zip"])
        for data in imported.map(\.bytes)+(try disk.map{try Data(contentsOf:$0.url)}) {
            var files:[String:Data]=[:]
            try SaveOwner.visitArchiveFiles(data){files[$0]=$1}
            XCTAssertEqual(files.count,4)
            XCTAssertEqual(files["sce_sys/param.sfo"],metadata)
            XCTAssertEqual(files["save.dat"],Data([9]))
        }
        let single=try XCTUnwrap(SaveOwner.importDecryptedArchives(zip(Array(entries.prefix(5))),limit:65536).first)
        var names:[String]=[]
        try SaveOwner.visitArchiveFiles(single.bytes){name,_ in names.append(name)}
        XCTAssertEqual(names.count,4)
        XCTAssertFalse(names.contains(where:{$0.hasPrefix("__MACOSX/")}))
        XCTAssertThrowsError(try SaveOwner.importDecryptedArchives(zip(entries+[("__MACOSX/batch/._unknown",sidecar)]),limit:65536))
        var bad=entries
        bad[4].1=Data(repeating:1,count:26)
        XCTAssertThrowsError(try SaveOwner.importDecryptedArchives(zip(bad),limit:65536))
    }
}
