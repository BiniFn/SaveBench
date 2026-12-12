import XCTest
@testable import GarlicCore

final class PublishingAccessCacheTests:XCTestCase {
    func testSuccessfulPermissionExpiresAfterTenMinutes() {
        let cache=PublishingAccessCache(result:.allowed,checkedAt:100)
        XCTAssertTrue(cache.isFresh(at:699))
        XCTAssertFalse(cache.isFresh(at:700))
        XCTAssertFalse(cache.isFresh(at:99))
    }
    func testDeniedAndUnavailableAreRetriedSooner() {
        let denied=PublishingAccessCache(result:.denied,checkedAt:100)
        let unavailable=PublishingAccessCache(result:.unavailable,checkedAt:100)
        XCTAssertTrue(denied.isFresh(at:159))
        XCTAssertFalse(denied.isFresh(at:160))
        XCTAssertTrue(unavailable.isFresh(at:129))
        XCTAssertFalse(unavailable.isFresh(at:130))
    }
}
