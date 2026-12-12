import Foundation
import XCTest
@testable import GarlicCore

final class ActivityLogRetentionTests:XCTestCase {
    func testThreeHourCutoff() {
        let now=Date(timeIntervalSince1970:20000)
        let entries=[now.addingTimeInterval(-10801),now.addingTimeInterval(-10800),
                     now.addingTimeInterval(-10799),now]
        XCTAssertEqual(ActivityLogRetention.threeHours.retained(entries,now:now,date:{$0}),Array(entries.suffix(2)))
    }
    func testForeverPreservesAllEntriesIncludingBeyondPreviousCap() {
        let now=Date(timeIntervalSince1970:20000)
        let entries=(0..<700).map{now.addingTimeInterval(-Double($0)*3600)}
        XCTAssertEqual(ActivityLogRetention.forever.retained(entries,now:now,date:{$0}),entries)
    }
}
