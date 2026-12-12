import Foundation
import XCTest
@testable import GarlicCore

final class PhysicalTestingRegressions:XCTestCase {
    private struct Save:QueueSubmissionEntry {
        var id=UUID()
        var phase:String
        var job:Job?
        var batchID:UUID?
        var completedAt:Date?
    }

    func testResignDisplayUsesActualMembershipAcrossAcceptanceAndCompletion() {
        let stamp=Date()
        let accepted=Job(job_id:"batch-job",job_token:"token")
        let other=Job(job_id:"different-job",job_token:"token")
        var leader=Save(phase:"submitting")
        leader.batchID=leader.id
        var member=Save(phase:"submitting",batchID:leader.id)
        let pending=Save(phase:"pending")
        var separate=Save(phase:"known",job:other)
        func groups(_ items:[Save])->[[UUID]] {
            QueueBatchDisplay.groups(items,batchID:\.batchID,completedAt:\.completedAt).map{$0.map(\.id)}
        }
        let expected=[[leader.id,member.id],[pending.id],[separate.id]]
        XCTAssertEqual(groups([leader,pending,member,separate]),expected)

        leader.phase="known";leader.job=accepted
        member.phase="known";member.job=accepted
        XCTAssertEqual(groups([leader,pending,member,separate]),expected)

        leader.phase="done";leader.batchID=nil;leader.completedAt=stamp
        member.phase="done";member.batchID=nil;member.completedAt=stamp
        separate.phase="done";separate.completedAt=stamp
        XCTAssertEqual(groups([leader,pending,member,separate]),expected)
        member.completedAt=stamp.addingTimeInterval(1)
        XCTAssertEqual(groups([leader,pending,member,separate]).count,4)
    }

    func testExplicitResultHandoffAllowsCompletedJobsButKeepsActiveDuplicateProtection() {
        XCTAssertFalse(QueueRecovery.blocksExplicitResultHandoff(phase:"done"))
        XCTAssertFalse(QueueRecovery.blocksExplicitResultHandoff(phase:"failed"))
        for phase in ["pending","known","submitting","local-interrupted","running","unknown"] {
            XCTAssertTrue(QueueRecovery.blocksExplicitResultHandoff(phase:phase),phase)
        }
        XCTAssertTrue(QueueRecovery.blocksNewSubmissions(phase:"submitting",hasJob:false))
    }
    func testQueueDisplayPreservesStatusWithoutExposingWorkerDetailsInPrivacyMode() {
        let queued=QueueDisplayMessage(detail:"Queued 2 of 4",privateText:"Queued 2 of 4")
        XCTAssertEqual(queued.text(privateMode:true),"Queued 2 of 4")
        let running=QueueDisplayMessage(detail:"Resigning private save (2/8)",privateText:"Processing…")
        XCTAssertEqual(running.text(privateMode:false),"Resigning private save (2/8)")
        XCTAssertEqual(running.text(privateMode:true),"Processing…")
        let downloading=QueueDisplayMessage(detail:"Downloading result",privateText:"Downloading result")
        XCTAssertEqual(downloading.text(privateMode:true),"Downloading result")
    }

    func testNormalBatchEncryptionKeepsEligibilityAndIndividualRetry() {
        let account="0123456789abcdef"
        XCTAssertTrue(EncryptionQueueGrouping.eligible(officialHosted:true,account:account,hasTitleOverride:false,retryIndividually:false))
        XCTAssertFalse(EncryptionQueueGrouping.eligible(officialHosted:false,account:account,hasTitleOverride:false,retryIndividually:false))
        XCTAssertFalse(EncryptionQueueGrouping.eligible(officialHosted:true,account:"invalid",hasTitleOverride:false,retryIndividually:false))
        XCTAssertFalse(EncryptionQueueGrouping.eligible(officialHosted:true,account:account,hasTitleOverride:true,retryIndividually:false))
        XCTAssertFalse(EncryptionQueueGrouping.eligible(officialHosted:true,account:account,hasTitleOverride:false,retryIndividually:true))
    }

    func testJobLogDecodingAndDeduplicationAreScopedAndRedacted() async throws {
        func status(_ json:String)throws->JobStatus {try JSONDecoder().decode(JobStatus.self,from:Data(json.utf8))}
        let first=try status(#"{"status":"running","logs":[{"msg":"Mounting save"},{"msg":42},null,{},{"msg":"Mounting save"}]}"#)
        let next=try status(#"{"status":"running","logs":[{"msg":"Mounting save"},{"msg":"Copied sdimg_private_slot for 0123456789abcdef, job private-job at 192.168.1.5 with private-token and private-key"}]}"#)
        let invalid=try status(#"{"status":"done","logs":{}}"#)
        XCTAssertEqual(invalid.status,"done")
        XCTAssertTrue(invalid.logs.isEmpty)
        let history=HostedJobLogHistory()
        let job=Job(job_id:"private-job",job_token:"private-token")
        let initial=await history.additions(for:job,workerKey:"private-key",entries:first.logs)
        XCTAssertEqual(initial,["Mounting save"])
        let additional=await history.additions(for:job,workerKey:"private-key",entries:next.logs)
        XCTAssertEqual(additional,["Copied [hidden] for [hidden], job [hidden] at [hidden] with [hidden] and [hidden]"])
        let repeated=await history.additions(for:job,workerKey:"private-key",entries:next.logs)
        XCTAssertTrue(repeated.isEmpty)
        let distinct=await history.additions(for:Job(job_id:"another-job",job_token:nil),workerKey:"private-key",entries:first.logs)
        XCTAssertEqual(distinct,["Mounting save"])
    }
}
