import Foundation
import XCTest
@testable import GarlicCore

final class QueueResultCommitTests:XCTestCase {
    func testRegionResultUsesDestinationFilename()throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        let id=UUID(),job=root.appendingPathComponent(id.uuidString)
        try fm.createDirectory(at:job,withIntermediateDirectories:true)
        defer{try? fm.removeItem(at:root)}
        let staged=job.appendingPathComponent("staged")
        let bytes=Data([1,2,3])
        try bytes.write(to:staged)
        let file=QueueResultCommit.ResultFile(id:id,source:staged,operation:.encrypt,regionTitle:"PPSA54321",label:"PPSA54321 - slot.zip")
        try QueueResultCommit.commit([file],in:root){paths in
            let output=root.appendingPathComponent(try XCTUnwrap(paths[id]))
            XCTAssertEqual(output.lastPathComponent,"PPSA54321-slot-encrypt.zip")
            XCTAssertEqual(try Data(contentsOf:output),bytes)
        }
    }
    func testInterruptedBatchKeepsPriorCheckpointAndResults()throws {
        let fm=FileManager.default
        let root=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        try fm.createDirectory(at:root,withIntermediateDirectories:false)
        defer{try? fm.removeItem(at:root)}
        let ids=[UUID(),UUID()]
        let checkpoint=root.appendingPathComponent("queue.json")
        let files=try ids.enumerated().map{index,id -> QueueResultCommit.ResultFile in
            let job=root.appendingPathComponent(id.uuidString)
            try fm.createDirectory(at:job,withIntermediateDirectories:false)
            let input=job.appendingPathComponent("staged")
            try Data([UInt8(index)]).write(to:input)
            return .init(id:id,source:input,operation:.decrypt)
        }
        var previous:[UUID:String]=[:]
        try QueueResultCommit.commit(files,in:root){ paths in
            previous=paths
            try JSONEncoder().encode(paths).write(to:checkpoint,options:.atomic)
        }
        try Data([100]).write(to:files[0].source)
        XCTAssertThrowsError(try QueueResultCommit.commit(files,in:root){_ in XCTFail("Incomplete batch reached checkpoint")})
        XCTAssertEqual(try JSONDecoder().decode([UUID:String].self,from:Data(contentsOf:checkpoint)),previous)
        for (index,id) in ids.enumerated() {
            let path=try XCTUnwrap(previous[id])
            XCTAssertEqual(try Data(contentsOf:root.appendingPathComponent(path)),Data([UInt8(index)]))
        }
        for file in files {try Data([101]).write(to:file.source)}
        var interrupted:[UUID:String]=[:]
        XCTAssertThrowsError(try QueueResultCommit.commit(files,in:root){ paths in
            interrupted=paths
            throw CocoaError(.fileWriteOutOfSpace)
        })
        let recovered=try JSONDecoder().decode([UUID:String].self,from:Data(contentsOf:checkpoint))
        XCTAssertEqual(recovered,previous)
        QueueResultCommit.removeUnreferenced(in:root,ids:ids,outputs:Set(recovered.values))
        for path in previous.values {XCTAssertTrue(fm.fileExists(atPath:root.appendingPathComponent(path).path))}
        for path in interrupted.values {XCTAssertFalse(fm.fileExists(atPath:root.appendingPathComponent(path).path))}
    }
}
