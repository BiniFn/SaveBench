import XCTest
@testable import GarlicCore

final class GameCoverIndexTests:XCTestCase {
    func testIndexOnlyAcceptsKnownTitleIDsAndImageHost() {
        let bytes=Data(#"{"PPSA01284":"https://image.api.playstation.com/vulcan/a.png","PPSA01285":"https://evil.test/vulcan/b.png","../../test":"https://image.api.playstation.com/vulcan/c.png","PPSA01286":"http://image.api.playstation.com/vulcan/d.png"}"#.utf8)
        let index=GameCoverIndex.decode(bytes)
        XCTAssertEqual(index.count,1)
        XCTAssertNotNil(index["PPSA01284"])
    }
    func testOnlyMatchingConceptAndExplicitCoverRoles() {
        let bytes=Data(#"{"data":{"universalSearch":{"results":[{"id":"99","__typename":"Concept","media":[{"role":"MASTER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/wrong.png"}]},{"id":"42","__typename":"Concept","media":[{"role":"BACKGROUND","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/background.png"},{"role":"MASTER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/square.png"},{"role":"PORTRAIT_BANNER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/portrait.png"}]}]}}}"#.utf8)
        XCTAssertEqual(GameCoverCatalog.selectCover(bytes,concept:"42")?.lastPathComponent,"portrait.png")
        XCTAssertNil(GameCoverCatalog.selectCover(bytes,concept:"100"))
        let background=Data(#"{"data":{"universalSearch":{"results":[{"id":"42","__typename":"Concept","media":[{"role":"BACKGROUND","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/background.png"}]}]}}}"#.utf8)
        XCTAssertNil(GameCoverCatalog.selectCover(background,concept:"42"))
    }
    func testCatalogueFallbackAndCoverCandidates() {
        let bytes=Data(#"{"PPSA01547":{"concept":"10000730","name":"Grand Theft Auto VI","locale":"en-GB","cover":"https://image.api.playstation.com/vulcan/ap/rnd/202606/1818/cover.png"},"PPSA01284":{"concept":"10000176","name":"Returnal","locale":"en-US","cover":"https://evil.test/vulcan/cover.png"}}"#.utf8)
        let titles=GameCoverCatalog.decode(bytes)
        XCTAssertEqual(titles["PPSA01547"]?.fallbackCover?.lastPathComponent,"cover.png")
        XCTAssertNil(titles["PPSA01284"]?.fallbackCover)
        let media=Data(#"{"data":{"universalSearch":{"results":[{"id":"10000730","__typename":"Concept","media":[{"role":"MASTER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/square.png"},{"role":"PORTRAIT_BANNER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/portrait.png"}]}]}}}"#.utf8)
        XCTAssertEqual(GameCoverCatalog.coverCandidates(media,concept:"10000730").map(\.lastPathComponent),["portrait.png","square.png"])
    }
    func testExactConceptCoverCandidates() {
        let response=Data(#"{"data":{"conceptRetrieve":{"id":"42","media":[{"role":"GAMEHUB_COVER_ART","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/wide.png"},{"role":"MASTER","type":"IMAGE","url":"https://image.api.playstation.com/vulcan/square.png"},{"role":"PORTRAIT_BANNER","url":"https://image.api.playstation.com/vulcan/portrait.png"},{"role":"PORTRAIT_BANNER","type":"VIDEO","url":"https://image.api.playstation.com/vulcan/video.png"},{"role":"MASTER","url":"https://example.com/vulcan/wrong.png"}]}}}"#.utf8)
        XCTAssertEqual(GameCoverCatalog.conceptCoverCandidates(response,concept:"42").map(\.lastPathComponent),["portrait.png","square.png"])
        XCTAssertTrue(GameCoverCatalog.conceptCoverCandidates(response,concept:"99").isEmpty)
        let noID=Data(#"{"data":{"conceptRetrieve":{"media":[{"role":"MASTER","url":"https://image.api.playstation.com/vulcan/cover.png"}]}}}"#.utf8)
        XCTAssertEqual(GameCoverCatalog.conceptCoverCandidates(noID,concept:"42").first?.lastPathComponent,"cover.png")
        let missing=Data(#"{"data":{"conceptRetrieve":null}}"#.utf8)
        XCTAssertTrue(GameCoverCatalog.conceptCoverCandidates(missing,concept:"42").isEmpty)
    }
    func testRejectsCredentialsAndOtherPaths() {
        XCTAssertNil(GameCoverIndex.trustedURL("https://user:pass@image.api.playstation.com/vulcan/a.png"))
        XCTAssertNil(GameCoverIndex.trustedURL("https://image.api.playstation.com/other"))
        XCTAssertNil(GameCoverIndex.trustedURL("https://image.api.playstation.com:1234/vulcan/a.png"))
    }
}
