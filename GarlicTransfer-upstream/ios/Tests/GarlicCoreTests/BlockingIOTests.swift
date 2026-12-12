import Foundation
import XCTest
@testable import GarlicCore

final class BlockingIOTests:XCTestCase {
    func testCancellationReachesRunningWorkAndUnwinds()async throws {
        let started=AsyncStream<Void>.makeStream()
        let task=Task {
            try await BlockingIO.run {
                started.continuation.yield(())
                defer{started.continuation.finish()}
                let end=Date().addingTimeInterval(2)
                while Date()<end {
                    try BlockingIO.checkCancellation()
                    Thread.sleep(forTimeInterval:0.005)
                }
            }
        }
        var events=started.stream.makeAsyncIterator()
        _=await events.next()
        task.cancel()
        do {
            try await task.value
            XCTFail("Blocking work should observe cancellation")
        } catch is CancellationError {}
        let after:Void?=await events.next()
        XCTAssertNil(after)
    }

    func testEOFRequiresZeroBytesAndTheHeaderBoundary() {
        XCTAssertTrue(TransferSocketClosure.eof(bytesRead:0).isCleanHeaderEOF(readingHeader:true))
        XCTAssertFalse(TransferSocketClosure.eof(bytesRead:0).isCleanHeaderEOF(readingHeader:false))
        XCTAssertFalse(TransferSocketClosure.eof(bytesRead:1).isCleanHeaderEOF(readingHeader:true))
        XCTAssertFalse(TransferSocketClosure.transport.isCleanHeaderEOF(readingHeader:true))
    }
}
