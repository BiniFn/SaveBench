import XCTest
@testable import GarlicCore
final class RegionTests:XCTestCase {
    private func fixture()->Data {
        var data=Data([0,80,83,70])
        data.append(DownloadWire.le32(0x101));data.append(DownloadWire.le32(52));data.append(DownloadWire.le32(72));data.append(DownloadWire.le32(2))
        data.append(DownloadWire.le16(0));data.append(DownloadWire.le16(0x0204));data.append(DownloadWire.le32(10));data.append(DownloadWire.le32(12));data.append(DownloadWire.le32(0))
        data.append(DownloadWire.le16(9));data.append(DownloadWire.le16(4));data.append(DownloadWire.le32(8));data.append(DownloadWire.le32(8));data.append(DownloadWire.le32(12))
        data.append(Data("TITLE_ID\0ACCOUNT_ID\0".utf8))
        data.append(Data("PPSA12345\0".utf8));data.append(Data(repeating:0,count:2));data.append(Data([1,2,3,4,5,6,7,8]))
        return data
    }
    func testSampleExtraction()throws {
        let key=Data(repeating:7,count:1024)
        let entries:[SaveOwner.HandoffEntry]=[
            .init(name:"wrapped/sce_sys/param.sfo",bytes:fixture()),
            .init(name:"wrapped/sce_sys/keystone",bytes:key),
            .init(name:"wrapped/chives.json",bytes:Data(#"{"title_id":"PPSA12345"}"#.utf8))]
        let zip=try SaveOwner.storedZIP(entries,limit:65536)
        let sample=try SaveOwner.regionSample(zip)
        XCTAssertEqual(sample.titleID,"PPSA12345")
        XCTAssertEqual(sample.keystone,key)
        XCTAssertThrowsError(try SaveOwner.regionSample(SaveOwner.storedZIP(Array(entries.dropLast()),limit:65536)))
        var mismatch=entries
        mismatch[2] = .init(name:"wrapped/chives.json",bytes:Data(#"{"title_id":"PPSA54321"}"#.utf8))
        XCTAssertThrowsError(try SaveOwner.regionSample(SaveOwner.storedZIP(mismatch,limit:65536)))
        var wrongKey=entries
        wrongKey[1] = .init(name:"other/sce_sys/keystone",bytes:key)
        XCTAssertThrowsError(try SaveOwner.regionSample(SaveOwner.storedZIP(wrongKey,limit:65536)))
        wrongKey[1] = .init(name:"wrapped/sce_sys/keystone",bytes:Data([1]))
        XCTAssertThrowsError(try SaveOwner.regionSample(SaveOwner.storedZIP(wrongKey,limit:65536)))
    }
    func testRelatedTitles() {
        let index=GameTitleIndex(tsv:"PPSA12345\tExample Game\nPPSA54321\tExample Game\nPPSA11111\tAnother Game")
        XCTAssertEqual(DestinationTitles.related(["PPSA12345","PPSA54321","PPSA11111","PPSA22222"],source:"PPSA12345",index:index),["PPSA54321"])
        XCTAssertEqual(DestinationTitles.related(["PPSA54321"],source:"PPSA22222",index:index),[])
    }
    func testMetadataOnlyRegionPreservesSourceKeyAndPayload()throws {
        let key=Data(repeating:7,count:96),payload=Data([9,8,7,6])
        let entries:[SaveOwner.HandoffEntry]=[
            .init(name:"sce_sys/param.sfo",bytes:fixture()),
            .init(name:"sce_sys/keystone",bytes:key),
            .init(name:"chives.json",bytes:Data(#"{"title_id":"PPSA12345"}"#.utf8)),
            .init(name:"data.bin",bytes:payload),
            .init(name:"PS5IMAGE",bytes:Data([1]))]
        let archive=try SaveOwner.storedZIP(entries,limit:65536)
        let output=try SaveOwner.prepareRegion(archive,target:"PPSA54321",keystone:nil,limit:65536)
        let sample=try SaveOwner.regionSample(output)
        XCTAssertEqual(sample.titleID,"PPSA54321")
        XCTAssertEqual(sample.keystone,key)
        XCTAssertEqual(try SaveOwner.regionSample(archive).titleID,"PPSA12345")
        var files:[String:Data]=[:]
        try SaveOwner.visitArchiveFiles(output){files[$0]=$1}
        XCTAssertEqual(files["data.bin"],payload)
        XCTAssertNil(files["PS5IMAGE"])
        XCTAssertThrowsError(try SaveOwner.prepareRegion(archive,target:"PPSA12345",keystone:nil,limit:65536))
        let replacement=Data(repeating:2,count:96)
        let compatible=try SaveOwner.prepareRegion(archive,target:"PPSA54321",keystone:replacement,limit:65536)
        XCTAssertEqual(try SaveOwner.regionSample(compatible).keystone,replacement)
    }
    func testRegionImportWithVerifiedAppleDouble()throws {
        let sidecar=Data([0,5,22,7]+Array(repeating:UInt8(0),count:22))
        let entries:[SaveOwner.HandoffEntry]=[
            .init(name:"wrapped/sce_sys/param.sfo",bytes:fixture()),
            .init(name:"wrapped/sce_sys/keystone",bytes:Data(repeating:7,count:96)),
            .init(name:"wrapped/chives.json",bytes:Data(#"{"title_id":"PPSA12345"}"#.utf8)),
            .init(name:"wrapped/data.bin",bytes:Data([9])),
            .init(name:"__MACOSX/wrapped/sce_sys/._param.sfo",bytes:sidecar)]
        let archive=try SaveOwner.storedZIP(entries,limit:65536)
        XCTAssertEqual(try SaveOwner.regionSample(archive).titleID,"PPSA12345")
        let result=try SaveOwner.prepareRegion(archive,target:"PPSA54321",keystone:nil,limit:65536)
        XCTAssertEqual(try SaveOwner.regionSample(result).titleID,"PPSA54321")
        XCTAssertEqual(try SaveOwner.regionSample(archive).titleID,"PPSA12345")
        var names:[String]=[]
        try SaveOwner.visitArchiveFiles(result){name,_ in names.append(name)}
        XCTAssertFalse(names.contains(where:{$0.hasPrefix("__MACOSX/")}))
        let bad=Array(entries.dropLast())+[SaveOwner.HandoffEntry(name:"__MACOSX/wrapped/sce_sys/._missing",bytes:sidecar)]
        XCTAssertThrowsError(try SaveOwner.prepareRegion(SaveOwner.storedZIP(bad,limit:65536),target:"PPSA54321",keystone:nil,limit:65536))
    }
    func testRegionCopy()throws {
        let original=fixture()
        let (patched,source)=try SaveOwner.patchRegionSFO(original,target:"PPSA54321")
        XCTAssertEqual(source,"PPSA12345")
        XCTAssertEqual(try SaveOwner.fromSFO(patched),"0102030405060708")
        XCTAssertEqual(try SaveOwner.patchRegionSFO(patched,target:"PPSA12345").0,original)
        let entries=[SaveOwner.HandoffEntry(name:"sce_sys/param.sfo",bytes:original),.init(name:"sce_sys/keystone",bytes:Data(repeating:1,count:96)),.init(name:"chives.json",bytes:Data(#"{"title_id":"PPSA12345"}"#.utf8)),.init(name:"PS5IMAGE",bytes:Data([1]))]
        let archive=try SaveOwner.storedZIP(entries,limit:65536)
        let region=try SaveOwner.prepareRegion(archive,target:"PPSA54321",keystone:Data(repeating:2,count:96),limit:65536)
        XCTAssertEqual(try SaveOwner.fromZIP(region),"0102030405060708")
        XCTAssertThrowsError(try SaveOwner.prepareRegion(archive,target:"PPSA54321",keystone:Data([1]),limit:65536))
        XCTAssertThrowsError(try SaveOwner.patchRegionSFO(original,target:"bad"))
    }
}
