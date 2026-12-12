import XCTest
@testable import GarlicCore

final class UploadSafetyTests:XCTestCase {
    func testIdleWatch(){
        var watch=UploadIdleWatch()
        XCTAssertEqual(watch.check(at:1000),.none)
        watch.activity(at:0)
        XCTAssertEqual(watch.check(at:59),.none)
        XCTAssertEqual(watch.check(at:60),.warn)
        XCTAssertEqual(watch.check(at:61),.none)
        watch.beginKeys()
        XCTAssertEqual(watch.check(at:1000),.none)
        watch.endKeys(at:1000)
        XCTAssertEqual(watch.check(at:1060),.warn)
        XCTAssertEqual(watch.check(at:1360),.stop)
        watch.beginPayload()
        XCTAssertEqual(watch.check(at:2000),.none)
    }
    func testInstallationAndNamedCredentialRedaction() {
        let input="X-Installation-Id: demo-installation; workerKey=demo-volunteer; repeated demo-opaque"
        let safe=PrivacyText.redactCredentials(input,known:["demo-opaque"])
        XCTAssertEqual(safe,"[hidden]; [hidden]; repeated [hidden]")
    }

    func testCredentialRedactionIncludesSchemesAndQuotedHeaders() {
        let message = #"""Authorization": "Bearer secret-alpha", Proxy-Authorization: Basic secret-beta, bearer secret-gamma, X-Job-Token: secret-delta, "worker_key":"secret-epsilon", echo secret-zeta; timed out"#
        let output=PrivacyText.redactCredentials(message,known:["secret-zeta"])
        XCTAssertFalse(output.contains("secret-"))
        XCTAssertTrue(output.contains("timed out"))
        XCTAssertFalse(PrivacyText.redact("Authorization: Bearer secret-omega").contains("secret-omega"))
    }

    func testPrivacy(){
        let text=PrivacyText.redact("Uploading PPSA12345 for Demo User at 192.168.0.20, user@example.com, 0123456789abcdef",names:["Demo User"])
        XCTAssertTrue(text.contains("Uploading PPSA12345"))
        XCTAssertFalse(text.contains("Demo User"))
        XCTAssertFalse(text.contains("192.168"))
        XCTAssertFalse(text.contains("example.com"))
        XCTAssertFalse(text.contains("0123456789abcdef"))
    }
}
