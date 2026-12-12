import XCTest
@testable import GarlicCore

final class PSNAccountsTests: XCTestCase {
    func testRestoreAccountMustMatchDestinationCatalogue() {
        let target="EFCDAB8967452301"
        XCTAssertTrue(ConsoleAccountIdentity.matchesWorkerID(target,uuid:"0123456789abcdef",numeric:nil))
        XCTAssertTrue(ConsoleAccountIdentity.matchesWorkerID(target,uuid:nil,numeric:"81985529216486895"))
        XCTAssertFalse(ConsoleAccountIdentity.matchesWorkerID(target,uuid:"0123456789abcdee",numeric:nil))
        XCTAssertFalse(ConsoleAccountIdentity.matchesWorkerID(target,uuid:"0000000000000000",numeric:"0"))
    }
    func testDownloadProfileWritePolicy() {
        func allowed(_ phase:String,busy:Bool=true,downloading:Bool=true,adding:Bool=true,permitted:Bool=true,available:Bool=true)->Bool {
            PSNAccountWritePolicy.allowsSave(accountsAvailable:available,busy:busy,downloading:downloading,phase:phase,adding:adding,allowDownloadSession:permitted)
        }
        XCTAssertTrue(allowed("select"))
        XCTAssertTrue(allowed("finish"))
        XCTAssertFalse(allowed("receiving"))
        XCTAssertFalse(allowed("closing"))
        XCTAssertFalse(allowed("select",adding:false))
        XCTAssertFalse(allowed("select",permitted:false))
        XCTAssertFalse(allowed("select",downloading:false))
        XCTAssertFalse(allowed("select",available:false))
        XCTAssertTrue(allowed("idle",busy:false,downloading:false,adding:false,permitted:false))
        XCTAssertFalse(allowed("idle",busy:false,available:false))
    }
    func testSaveSelectAndRoundtrip() throws {
        var store = PSNAccounts()
        try store.save(name:"  Main  ",accountID:" ABCDEF0123456789 ")
        let id = try XCTUnwrap(store.accounts.first?.id)
        try store.select(id)
        XCTAssertEqual(try store.target(manual:""),"abcdef0123456789")
        XCTAssertEqual(store.accounts.first?.name,"Main")
        XCTAssertEqual(try JSONDecoder().decode(PSNAccounts.self,from:JSONEncoder().encode(store)),store)
    }
    func testDefaultAccountSelectionAndFallback() throws {
        var store=PSNAccounts()
        try store.save(name:"First",accountID:"0123456789abcdef")
        let first=try XCTUnwrap(store.accounts.first?.id)
        XCTAssertEqual(store.defaultID,first)
        XCTAssertEqual(store.selectedID,first)
        try store.save(name:"Second",accountID:"1111111111111111")
        let second=try XCTUnwrap(store.accounts.last?.id)
        try store.setDefault(second)
        try store.select(nil)
        XCTAssertEqual(store.defaultID,second)
        store.selectDefault()
        XCTAssertEqual(store.selectedID,second)
        let restored=try JSONDecoder().decode(PSNAccounts.self,from:JSONEncoder().encode(store))
        XCTAssertEqual(restored.defaultID,second)
        store.remove(second)
        XCTAssertEqual(store.defaultID,first)
        XCTAssertEqual(store.selectedID,first)
    }
    func testStrictRegionTitleMatching() {
        let index=GameTitleIndex(tsv:"PPSA00001\tGame A\nPPSA00002\tGame A\nPPSA00003\tGame B")
        XCTAssertTrue(DestinationTitles.isRelatedDestination("PPSA00002",source:"PPSA00001",index:index))
        XCTAssertFalse(DestinationTitles.isRelatedDestination("PPSA00001",source:"PPSA00001",index:index))
        XCTAssertFalse(DestinationTitles.isRelatedDestination("PPSA00003",source:"PPSA00001",index:index))
        XCTAssertFalse(DestinationTitles.isRelatedDestination("PPSA99999",source:"PPSA00001",index:index))
    }
    func testRegionWarningsRequireConfirmationWithoutBlockingValidIDs() {
        for match in [DestinationTitles.RegionMatch.review,.unverified,.differentGame] {
            XCTAssertFalse(match.allowsConversion(confirmed:false))
            XCTAssertTrue(match.allowsConversion(confirmed:true))
        }
        XCTAssertTrue(DestinationTitles.RegionMatch.matching.allowsConversion(confirmed:false))
        XCTAssertFalse(DestinationTitles.RegionMatch.invalid.allowsConversion(confirmed:true))
    }
    func testRegionConceptAndLocalizedNames() {
        let index=GameTitleIndex(tsv:"PPSA01547\tGrand Theft Auto VI\nPPSA29660\tグランド・セフト・オートVI\nPPSA00001\tDifferent Game\nPPSA00002\tGrand Theft Auto VI Soundtrack")
        let data=Data(#"{"PPSA01547":{"concept":"10000730","name":"Grand Theft Auto VI","locale":"en-GB"},"PPSA29660":{"concept":"10000730","name":"Grand Theft Auto VI","locale":"ja-JP"},"PPSA00001":{"concept":"99","name":"Different Game","locale":"en-US"},"PPSA00002":{"concept":"10000730","name":"Soundtrack","locale":"en-US"}}"#.utf8)
        let concepts=GameCoverCatalog.decode(data)
        func match(_ id:String)->DestinationTitles.RegionMatch {DestinationTitles.regionMatch(id,source:"PPSA01547",index:index,concepts:concepts)}
        XCTAssertEqual(match("PPSA29660"),.review)
        XCTAssertEqual(match("PPSA00001"),.differentGame)
        XCTAssertEqual(match("PPSA00002"),.differentGame)
        XCTAssertEqual(match("PPSA99999"),.unverified)
        XCTAssertEqual(match("PPSA01547"),.invalid)
        XCTAssertEqual(match("invalid"),.invalid)
    }
    func testManualAndExactBytes() throws {
        var store = PSNAccounts()
        try store.save(name:"Main",accountID:"0123456789abcdef")
        try store.select(nil)
        XCTAssertEqual(try store.target(manual:" EFCDAB8967452301 "),"efcdab8967452301")
        XCTAssertThrowsError(try store.target(manual:"bad"))
    }
    func testDuplicateAndInvalid() throws {
        var store = PSNAccounts()
        try store.save(name:"Main",accountID:"0123456789abcdef")
        let before = store
        XCTAssertThrowsError(try store.save(name:"main",accountID:"1111111111111111"))
        XCTAssertThrowsError(try store.save(name:"Other",accountID:"0123456789ABCDEF"))
        XCTAssertThrowsError(try store.save(name:"",accountID:"bad"))
        XCTAssertEqual(store,before)
    }
    func testEditAndRemoveSelection() throws {
        var store = PSNAccounts()
        try store.save(name:"First",accountID:"0123456789abcdef")
        let id = try XCTUnwrap(store.accounts.first?.id)
        try store.select(id)
        try store.save(id:id,name:"Renamed",accountID:"1111111111111111")
        XCTAssertEqual(store.selected?.name,"Renamed")
        XCTAssertEqual(try store.target(manual:""),"1111111111111111")
        store.remove(id)
        XCTAssertNil(store.selectedID)
        XCTAssertThrowsError(try store.target(manual:""))
    }
}

final class ConsoleAccountIdentityTests:XCTestCase {
    func testExternalUploadUsesDownloadAccountIdentity()throws {
        let target="efcdab8967452301"
        func row(_ id:String?="1",_ uuid:String?=nil,_ numeric:String?=nil)->ConsoleAccountIdentity.CatalogueUser {
            .init(userID:id,name:"Synthetic profile",uuid:uuid,numeric:numeric)
        }
        XCTAssertEqual(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("1","0123456789abcdef","0")]).id,"00000001")
        XCTAssertEqual(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("2",nil,"81985529216486895")]).id,"00000002")
        XCTAssertEqual(try ConsoleAccountIdentity.uniqueUploadUser(target.uppercased(),rows:[row("3","0000000000000000","81985529216486895")]).id,"00000003")
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("1","0123456789abcdee","81985529216486895")]))
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("1","0123456789abcdef"),row("2",nil,"81985529216486895")]))
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("1","0123456789abcdef"),row(nil,"0123456789abcdef")]))
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[row("bad","0123456789abcdef")]))
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser(target,rows:[]))
        XCTAssertThrowsError(try ConsoleAccountIdentity.uniqueUploadUser("0000000000000000",rows:[row("1",nil,"0")]))
        XCTAssertEqual(try ConsoleAccountIdentity.uniqueUploadUser("ffffffffffffffff",rows:[row("7",nil,"18446744073709551615")]).id,"00000007")
    }
    func testLocalUserIDFormats() {
        XCTAssertEqual(ConsoleAccountIdentity.localUserID("287454020"),"11223344")
        XCTAssertEqual(ConsoleAccountIdentity.localUserID("-1"),"ffffffff")
        XCTAssertEqual(ConsoleAccountIdentity.localUserID("4294967295"),"ffffffff")
        XCTAssertEqual(ConsoleAccountIdentity.localUserID("0x11223344"),"11223344")
        XCTAssertEqual(ConsoleAccountIdentity.localUserID("abcdef01"),"abcdef01")
        XCTAssertNil(ConsoleAccountIdentity.localUserID("invalid"))
        XCTAssertNil(ConsoleAccountIdentity.localUserID("4294967296"))
    }
    func testWorkerByteOrder() {
        XCTAssertEqual(ConsoleAccountIdentity.canonical(uuid:"0102030405060708",numeric:nil),"0102030405060708")
        XCTAssertEqual(ConsoleAccountIdentity.workerID(uuid:"0102030405060708",numeric:nil),"0807060504030201")
        XCTAssertEqual(ConsoleAccountIdentity.workerID(uuid:nil,numeric:"72623859790382856"),"0807060504030201")
        XCTAssertEqual(ConsoleAccountIdentity.workerID(uuid:nil,numeric:"-1"),"ffffffffffffffff")
        XCTAssertEqual(ConsoleAccountIdentity.workerID(uuid:"0000000000000000",numeric:"1"),"0100000000000000")
        XCTAssertNil(ConsoleAccountIdentity.workerID(uuid:"0000000000000000",numeric:"0"))
        XCTAssertNil(ConsoleAccountIdentity.workerID(uuid:"invalid",numeric:nil))
    }
}
