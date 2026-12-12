import XCTest
@testable import GarlicCore
final class TransferOraclePolicyTests:XCTestCase {
    func testLegacyMigrationAndExplicitChoice() {
        XCTAssertTrue(TransferOraclePolicy.initialChoice(saved:nil,legacyLocal:true))
        XCTAssertFalse(TransferOraclePolicy.initialChoice(saved:nil,legacyLocal:false))
        XCTAssertFalse(TransferOraclePolicy.initialChoice(saved:false,legacyLocal:true))
        XCTAssertTrue(TransferOraclePolicy.initialChoice(saved:true,legacyLocal:false))
    }
    func testReadinessDoesNotFallBackToOtherBackend() {
        XCTAssertTrue(TransferOraclePolicy.ready(local:true,localConfigured:true,remoteAuthorized:false))
        XCTAssertTrue(TransferOraclePolicy.ready(local:false,localConfigured:false,remoteAuthorized:true))
        XCTAssertFalse(TransferOraclePolicy.ready(local:true,localConfigured:false,remoteAuthorized:true))
        XCTAssertFalse(TransferOraclePolicy.ready(local:false,localConfigured:true,remoteAuthorized:false))
    }
}
