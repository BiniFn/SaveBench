import Foundation
import XCTest
@testable import GarlicCore

final class BatchDecryptTests:XCTestCase {
    func testGroupingAndLimit() {
        let ids=(0..<24).map{_ in UUID()}
        let inputs=ids.enumerated().map{index,id in BatchDecryptPolicy.Input(id:id,group:index==1 ? "other" : "game",name:"sdimg_\(index)",size:1024*1024)}
        let result=BatchDecryptPolicy.select(inputs,starting:ids[0])
        XCTAssertEqual(result.count,20)
        XCTAssertEqual(result,Array(ids.filter{$0 != ids[1]}.prefix(20)))
        XCTAssertFalse(result.contains(ids[1]))
    }
    func testSizeAndCollision() {
        let a=UUID(),b=UUID(),c=UUID()
        let inputs:[BatchDecryptPolicy.Input]=[
            .init(id:a,group:"game",name:"sdimg_a",size:80*1024*1024),
            .init(id:b,group:"game",name:"sdimg_a",size:1024*1024),
            .init(id:c,group:"game",name:"sdimg_b",size:80*1024*1024)]
        XCTAssertEqual(BatchDecryptPolicy.select(inputs,starting:a),[a,c])
    }
    func testOneGiBBatchBoundary() {
        let mib=1024*1024
        XCTAssertEqual(BatchDecryptPolicy.maxBytes,1024*mib)
        XCTAssertEqual(BatchDecryptPolicy.maxBytes,WorkerClient.maxRemoteInput)
        let ids=(0..<21).map{_ in UUID()}
        let inputs=ids.enumerated().map{index,id in BatchDecryptPolicy.Input(id:id,group:"game",name:"sdimg_\(index)",size:51*mib)}
        XCTAssertEqual(BatchDecryptPolicy.select(inputs,starting:ids[0]),Array(ids.prefix(20)))
        let oversized=ids.enumerated().map{index,id in BatchDecryptPolicy.Input(id:id,group:"game",name:"sdimg_\(index)",size:64*mib)}
        XCTAssertEqual(BatchDecryptPolicy.select(oversized,starting:ids[0]).count,15)
    }
    func testRevokedQueueArchivesOnlyHostedUnfinishedInputs() {
        for phase in ["pending","known","submitting","failed"] {
            XCTAssertTrue(QueueRecovery.shouldArchiveRevokedInput(phase:phase,hasRemoteBinding:phase != "pending",hasOutput:false,localSelected:false))
        }
        for phase in ["done","saved-input","local-interrupted"] {
            XCTAssertFalse(QueueRecovery.shouldArchiveRevokedInput(phase:phase,hasRemoteBinding:false,hasOutput:false,localSelected:false))
        }
        XCTAssertFalse(QueueRecovery.shouldArchiveRevokedInput(phase:"pending",hasRemoteBinding:false,hasOutput:false,localSelected:true))
        XCTAssertTrue(QueueRecovery.shouldArchiveRevokedInput(phase:"known",hasRemoteBinding:true,hasOutput:false,localSelected:true))
        XCTAssertFalse(QueueRecovery.shouldArchiveRevokedInput(phase:"known",hasRemoteBinding:true,hasOutput:true,localSelected:false))
        XCTAssertFalse(QueueRecovery.isActivePhase(QueueRecovery.savedInputPhase))
        XCTAssertFalse(QueueRecovery.blocksExplicitResultHandoff(phase:QueueRecovery.savedInputPhase))
    }
    func testCompleteResultRequired()throws {
        try BatchDecryptPolicy.validateReturnedNames(expected:["sdimg_a","sdimg_b"],actual:["sdimg_b","sdimg_a"])
        XCTAssertThrowsError(try BatchDecryptPolicy.validateReturnedNames(expected:["sdimg_a","sdimg_b"],actual:["sdimg_a"]))
        XCTAssertThrowsError(try BatchDecryptPolicy.validateReturnedNames(expected:["sdimg_a","sdimg_b"],actual:["sdimg_a","sdimg_c"]))
    }
}
