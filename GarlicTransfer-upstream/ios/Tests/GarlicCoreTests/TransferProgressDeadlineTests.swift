import XCTest
@testable import GarlicCore

final class TransferProgressDeadlineTests:XCTestCase {
    func testNoProgressLeavesInitialIdleCutoffInPlace() {
        let timer=TransferProgressDeadline(now:500,remaining:3600,idle:60)
        XCTAssertEqual(timer.cutoff,560)
    }

    func testProgressExtendsIdleCutoffButNeverOverallLimit() {
        var timer=TransferProgressDeadline(now:20,remaining:125,idle:60)
        XCTAssertEqual(timer.cutoff,80)
        timer.progressed(at:79)
        XCTAssertEqual(timer.cutoff,139)
        timer.progressed(at:138)
        XCTAssertEqual(timer.cutoff,145)
        var hardOnly=TransferProgressDeadline(now:20,remaining:125,idle:nil)
        hardOnly.progressed(at:100)
        XCTAssertEqual(hardOnly.cutoff,145)
    }
}
