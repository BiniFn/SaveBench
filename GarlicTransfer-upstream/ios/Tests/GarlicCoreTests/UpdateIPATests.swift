import Foundation
import XCTest
@testable import GarlicCore

final class UpdateIPATests:XCTestCase {
    private func ipa(bundle:String="dev.garlictransfer.ios",cpu:UInt32=0x0100000c,build:String="275")throws->Data {
        let plist=try PropertyListSerialization.data(fromPropertyList:[
            "CFBundleIdentifier":bundle,"CFBundleExecutable":"GarlicTransferIOS",
            "CFBundleShortVersionString":"0.4.23","GarlicBuildVersion":"0.4.23",
            "CFBundleVersion":build,"GarlicBuildNumber":build
        ],format:.binary,options:0)
        let header:[UInt32]=[0xfeedfacf,cpu,0,2,1,8,0,0,2,8]
        return try SaveOwner.storedZIP([
            .init(name:"Payload/GarlicTransferIOS.app/Info.plist",bytes:plist),
            .init(name:"Payload/GarlicTransferIOS.app/GarlicTransferIOS",bytes:Data(header.flatMap{DownloadWire.le32($0)}))
        ],limit:65536)
    }

    func testPublicIPAIdentityAndExecutable()throws {
        let expected=try XCTUnwrap(AppBuildVersion(version:"0.4.23",build:275))
        let valid=try ipa()
        XCTAssertEqual(try SaveOwner.validateRawUpdateIPA(valid,expected:expected),valid)
        XCTAssertThrowsError(try SaveOwner.validateRawUpdateIPA(ipa(bundle:"other.app"),expected:expected))
        XCTAssertThrowsError(try SaveOwner.validateRawUpdateIPA(ipa(build:"276"),expected:expected))
        XCTAssertThrowsError(try SaveOwner.validateRawUpdateIPA(ipa(cpu:7),expected:expected))
        XCTAssertThrowsError(try SaveOwner.validateRawUpdateIPA(Data("not an IPA".utf8),expected:expected))
    }

    func testExtractOnlyExpectedIPA()throws {
        let inner=try ipa()
        let outer=try SaveOwner.storedZIP([.init(name:"GarlicTransfer-iOS-prototype-unsigned.ipa",bytes:inner)],limit:65536)
        XCTAssertEqual(try SaveOwner.updateIPA(outer),inner)
        let renamed=try SaveOwner.storedZIP([.init(name:"GarlicTransfer-iOS-0.4.23.ipa",bytes:inner)],limit:65536)
        XCTAssertEqual(try SaveOwner.updateIPA(renamed,expected:AppBuildVersion(version:"0.4.23",build:275)),inner)
        let wrong=try SaveOwner.storedZIP([.init(name:"Other.ipa",bytes:inner)],limit:65536)
        XCTAssertThrowsError(try SaveOwner.updateIPA(wrong))
        let invalid=try SaveOwner.storedZIP([.init(name:"GarlicTransfer-iOS-prototype-unsigned.ipa",bytes:Data(repeating:0,count:100))],limit:65536)
        XCTAssertThrowsError(try SaveOwner.updateIPA(invalid))
    }
}
