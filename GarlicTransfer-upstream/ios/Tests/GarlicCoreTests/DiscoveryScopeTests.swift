import XCTest
@testable import GarlicCore
final class DiscoveryScopeTests: XCTestCase {
    func testSmallSubnet() {
        let ip = IPv4DiscoveryScope.parse("192.168.4.70")!
        let targets = IPv4DiscoveryScope.targets(local: ip, mask: 0xffffffc0)
        XCTAssertEqual(targets.count, 61)
        XCTAssertEqual(IPv4DiscoveryScope.text(targets.first!), "192.168.4.65")
        XCTAssertFalse(targets.contains(ip))
        XCTAssertEqual(IPv4DiscoveryScope.text(targets.last!), "192.168.4.126")
    }
    func testLargeSubnetBoundedAndCachedAddress() {
        let ip = IPv4DiscoveryScope.parse("192.168.4.210")!
        let cached = IPv4DiscoveryScope.parse("192.168.5.191")!
        let targets = IPv4DiscoveryScope.targets(local: ip, mask: 0xffff0000, preferred: cached)
        XCTAssertEqual(targets.first, cached)
        XCTAssertLessThanOrEqual(targets.count, 254)
        XCTAssertTrue(targets.allSatisfy { IPv4DiscoveryScope.allowed($0, local: ip, mask: 0xffff0000) })
    }
    func testWorkerDiscoveryUsesOnlyExplicitTarget() {
        let local=IPv4DiscoveryScope.parse("192.168.4.70")!
        let peer=IPv4DiscoveryScope.parse("192.168.4.71")!
        let external=IPv4DiscoveryScope.parse("192.168.5.71")!
        XCTAssertEqual(IPv4DiscoveryScope.workerTargets(local:local,mask:0xffffff00,manual:peer,preferred:nil,discovered:[]),[peer])
        XCTAssertTrue(IPv4DiscoveryScope.workerTargets(local:local,mask:0xffffff00,manual:external,preferred:peer,discovered:[]).isEmpty)
    }
    func testWorkerDiscoveryPrioritizesAndDeduplicates() {
        let local=IPv4DiscoveryScope.parse("192.168.4.70")!
        let cached=IPv4DiscoveryScope.parse("192.168.5.71")!
        let discovered=IPv4DiscoveryScope.parse("192.168.6.72")!
        let outside=IPv4DiscoveryScope.parse("8.8.8.8")!
        let result=IPv4DiscoveryScope.workerTargets(local:local,mask:0xfffffc00,manual:nil,preferred:cached,discovered:[discovered,cached,outside])
        XCTAssertEqual(Array(result.prefix(2)),[cached,discovered])
        XCTAssertEqual(result.count,Set(result).count)
        XCTAssertLessThanOrEqual(result.count,1022)
        XCTAssertTrue(result.allSatisfy{IPv4DiscoveryScope.allowed($0,local:local,mask:0xfffffc00)})
    }
    func testRejectInvalidOrExternalAddresses() {
        let ip = IPv4DiscoveryScope.parse("192.168.4.210")!
        XCTAssertNil(IPv4DiscoveryScope.parse("1.2.3.256"))
        XCTAssertNil(IPv4DiscoveryScope.parse("1.2..3"))
        for text in ["8.8.8.8", "224.0.0.1", "192.168.4.0", "192.168.4.255", "192.168.4.210", "192.168.5.1"] {
            XCTAssertFalse(IPv4DiscoveryScope.allowed(IPv4DiscoveryScope.parse(text)!, local: ip, mask: 0xffffff00))
        }
    }
}
