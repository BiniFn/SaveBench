import Foundation
import XCTest
@testable import GarlicCore

final class DiskSaveIOTests:XCTestCase {
    private func withFolder(_ body:(URL)throws->Void)throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? FileManager.default.removeItem(at:root)}
        try body(root)
    }
    #if canImport(CryptoKit)
    func testDownloadedCopyRejectsSameSizeChangesAndMissingChecksum()throws {
        try withFolder {root in
            let file=root.appendingPathComponent("save")
            let digest="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
            try Data("abc".utf8).write(to:file)
            XCTAssertEqual(try DiskSaveIO.verifyDownloadedCopy(file,size:3,sha256:digest.uppercased()),digest)
            XCTAssertThrowsError(try DiskSaveIO.verifyDownloadedCopy(file,size:3,sha256:""))
            XCTAssertThrowsError(try DiskSaveIO.verifyDownloadedCopy(file,size:2,sha256:digest))
            try Data("abd".utf8).write(to:file)
            XCTAssertThrowsError(try DiskSaveIO.verifyDownloadedCopy(file,size:3,sha256:digest))
            XCTAssertEqual(try Data(contentsOf:file),Data("abd".utf8))
        }
    }
    #endif
    func testStagingDoesNotReplaceExistingFilesOrLinks()throws {
        try withFolder {root in
            let first=root.appendingPathComponent("original")
            let link=root.appendingPathComponent("staging")
            let notYetCreated=root.appendingPathComponent("missing")
            let bytes=Data("original".utf8)
            try bytes.write(to:first)
            XCTAssertThrowsError(try DiskSaveIO.writeNewFile(first){_ in XCTFail("Existing file opened")})
            try FileManager.default.createSymbolicLink(at:link,withDestinationURL:notYetCreated)
            XCTAssertThrowsError(try DiskSaveIO.writeNewFile(link){_ in XCTFail("Symbolic link opened")})
            XCTAssertEqual(try Data(contentsOf:first),bytes)
            XCTAssertFalse(FileManager.default.fileExists(atPath:notYetCreated.path))
        }
    }

    func testZIPRequiresFreshDirectoryWithoutExistingLinks()throws {
        try withFolder {root in
            let output=root.appendingPathComponent("output")
            let outside=root.appendingPathComponent("other")
            let zip=root.appendingPathComponent("save.zip")
            try FileManager.default.createDirectory(at:output,withIntermediateDirectories:false)
            try FileManager.default.createDirectory(at:outside,withIntermediateDirectories:false)
            try SaveOwner.storedZIP([.init(name:"folder/data.bin",bytes:Data([1]))],limit:1024).write(to:zip)
            try FileManager.default.createSymbolicLink(at:output.appendingPathComponent("folder"),withDestinationURL:outside)
            XCTAssertThrowsError(try SaveOwner.extractArchive(at:zip,to:output))
            XCTAssertTrue(try FileManager.default.contentsOfDirectory(atPath:outside.path).isEmpty)
        }
    }
    func testDiskArchiveAbovePrevious200MiBLimit()throws {
        try withFolder {root in
            let size=201*1024*1024
            let source=root.appendingPathComponent("source.bin")
            try Data([0xAB]).write(to:source)
            let handle=try FileHandle(forWritingTo:source)
            try handle.truncate(atOffset:UInt64(size))
            try handle.seek(toOffset:UInt64(size-1))
            try handle.write(contentsOf:Data([0xCD]))
            try handle.close()
            let zip=root.appendingPathComponent("large.zip")
            try DiskSaveIO.storedZIP([(name:"save.bin",url:source)],to:zip,limit:WorkerClient.maxRemoteInput)
            let archiveSize=try XCTUnwrap(zip.resourceValues(forKeys:[.fileSizeKey]).fileSize)
            XCTAssertGreaterThan(archiveSize,200*1024*1024)
            let output=root.appendingPathComponent("output")
            try FileManager.default.createDirectory(at:output,withIntermediateDirectories:false)
            try SaveOwner.extractArchive(at:zip,to:output)
            let restored=output.appendingPathComponent("save.bin")
            XCTAssertEqual(try restored.resourceValues(forKeys:[.fileSizeKey]).fileSize,size)
            XCTAssertEqual(try DiskSaveIO.prefix(restored,count:1),Data([0xAB]))
            let reader=try FileHandle(forReadingFrom:restored)
            defer{try? reader.close()}
            try reader.seek(toOffset:UInt64(size-1))
            XCTAssertEqual(try reader.read(upToCount:1),Data([0xCD]))
            let rejected=root.appendingPathComponent("rejected.zip")
            XCTAssertThrowsError(try DiskSaveIO.storedZIP([(name:"save.bin",url:source)],to:rejected,limit:200*1024*1024))
            XCTAssertFalse(FileManager.default.fileExists(atPath:rejected.path))
        }
    }
    func testStoredArchiveRoundTripAndLimit()throws {
        try withFolder {root in
            let input=root.appendingPathComponent("input")
            let data=Data(repeating:0xAB,count:DiskSaveIO.blockSize*3+7)
            try data.write(to:input)
            let zip=root.appendingPathComponent("archive.zip")
            let files=[(name:"folder/data.bin",url:input)]
            try DiskSaveIO.storedZIP(files,to:zip,limit:2*1024*1024)
            let old=try SaveOwner.storedZIP([.init(name:"folder/data.bin",bytes:data)],limit:2*1024*1024)
            XCTAssertEqual(try Data(contentsOf:zip),old)
            let output=root.appendingPathComponent("output")
            try FileManager.default.createDirectory(at:output,withIntermediateDirectories:false)
            try SaveOwner.extractArchive(at:zip,to:output)
            XCTAssertEqual(try Data(contentsOf:output.appendingPathComponent("folder/data.bin")),data)
            let tooSmall=root.appendingPathComponent("too-small.zip")
            XCTAssertThrowsError(try DiskSaveIO.storedZIP(files,to:tooSmall,limit:data.count))
            XCTAssertFalse(FileManager.default.fileExists(atPath:tooSmall.path))
        }
    }
    func testEncryptedBatchExportPreservesNamesAndBytes()throws {
        try withFolder {root in
            var image=Data(repeating:0,count:8192)
            image[0]=2;image.replaceSubrange(0x800..<0x808,with:Data("pfsSKKey".utf8))
            let one=root.appendingPathComponent("one.zip"),two=root.appendingPathComponent("two.zip")
            try SaveOwner.storedZIP([.init(name:"sdimg_first",bytes:image)],limit:65536).write(to:one)
            try SaveOwner.storedZIP([.init(name:"sdimg_second",bytes:image)],limit:65536).write(to:two)
            let combined=root.appendingPathComponent("combined.zip")
            try DiskSaveIO.exportEncryptedBatch([one,two],to:combined,staging:root,limit:65536)
            let output=root.appendingPathComponent("output")
            try FileManager.default.createDirectory(at:output,withIntermediateDirectories:false)
            try SaveOwner.extractArchive(at:combined,to:output)
            XCTAssertEqual(try Data(contentsOf:output.appendingPathComponent("sdimg_first")),image)
            XCTAssertEqual(try Data(contentsOf:output.appendingPathComponent("sdimg_second")),image)
            let duplicate=root.appendingPathComponent("duplicate.zip")
            XCTAssertThrowsError(try DiskSaveIO.exportEncryptedBatch([one,one],to:duplicate,staging:root,limit:65536))
            XCTAssertFalse(FileManager.default.fileExists(atPath:duplicate.path))
        }
    }
    func testDeflatedExtractionAndCRC()throws {
        try withFolder {root in
            let fixture="UEsDBBQAAAAIAGMQhV2AdAl1IgAAAHAXAAAIAAAAZGF0YS5iaW7txKEJAAAIALBbxSCCyf+DR1i3sIqdzrJt27Zt27Zt248PUEsBAhQDFAAAAAgAYxCFXYB0CXUiAAAAcBcAAAgAAAAAAAAAAAAAAIABAAAAAGRhdGEuYmluUEsFBgAAAAABAAEANgAAAEgAAAAAAA=="
            let zip=root.appendingPathComponent("deflated.zip")
            let bytes=try XCTUnwrap(Data(base64Encoded:fixture))
            try bytes.write(to:zip)
            let output=root.appendingPathComponent("output")
            try FileManager.default.createDirectory(at:output,withIntermediateDirectories:false)
            try SaveOwner.extractArchive(at:zip,to:output)
            XCTAssertEqual(try Data(contentsOf:output.appendingPathComponent("data.bin")),Data(String(repeating:"garlic",count:1000).utf8))
            var corrupted=bytes;corrupted[72+16] ^= 1
            try corrupted.write(to:zip)
            let bad=root.appendingPathComponent("bad")
            try FileManager.default.createDirectory(at:bad,withIntermediateDirectories:false)
            XCTAssertThrowsError(try SaveOwner.extractArchive(at:zip,to:bad))
            XCTAssertFalse(FileManager.default.fileExists(atPath:bad.appendingPathComponent("data.bin").path))
        }
    }
    func testMultipartFileMatchesExistingBody()throws {
        try withFolder {root in
            let input=root.appendingPathComponent("save.bin"),output=root.appendingPathComponent("body")
            let bytes=Data(repeating:0x41,count:DiskSaveIO.blockSize+5)
            try bytes.write(to:input)
            try WorkerClient.writeMultipart(operation:.resign,account:"0123456789abcdef",file:input,size:bytes.count,boundary:"TEST",to:output)
            XCTAssertEqual(try Data(contentsOf:output),try WorkerClient.multipart(operation:.resign,account:"0123456789abcdef",filename:"save.bin",input:bytes,boundary:"TEST"))
        }
    }
}
