import Foundation
import XCTest
@testable import GarlicCore

final class SkinImportTests:XCTestCase {
    func testReadableTextColor() {
        for color:UInt32 in [0,0xffffff,0xff0000,0x00ff00,0x0000ff,0x777777,0x808080,0x123456] {
            let text=SkinDefinition.readableTextColor(on:color)
            XCTAssertGreaterThanOrEqual(SkinDefinition.contrast(color,text),4.5)
        }
        XCTAssertEqual(SkinDefinition.readableTextColor(on:0),0xffffff)
        XCTAssertEqual(SkinDefinition.readableTextColor(on:0xffffff),0)
    }
    func testDesktopManifest()throws {
        let json=Data(##"{"version":1,"name":"Cowboy","mode":"light","mascot":"mascot.png","colors":{"bg-main":"#fff6e6","bg-card":"#f2e4ce","skin-accent":"#9b5325"}}"##.utf8)
        let skin=try SkinDefinition(json:json)
        XCTAssertEqual(skin.name,"Cowboy")
        XCTAssertEqual(skin.mode,"light")
        XCTAssertEqual(skin.background,0xfff6e6)
        XCTAssertEqual(skin.card,0xf2e4ce)
        XCTAssertEqual(skin.accent,0x9b5325)
        let zip=try SaveOwner.storedZIP([.init(name:"Cowboy/skin.json",bytes:json),.init(name:"Cowboy/mascot.png",bytes:Data([137,80,78,71,13,10,26,10])),.init(name:"Cowboy/layout.html",bytes:Data([1]))],limit:65536)
        let result=try SaveOwner.importSkinPackages(zip)
        XCTAssertEqual(result.first?.definition,skin)
        XCTAssertNotNil(result.first?.mascotPNG)
    }
    func testBadManifestAndContrast()throws {
        XCTAssertThrowsError(try SkinDefinition(json:Data(##"{"version":99,"name":"Bad"}"##.utf8)))
        XCTAssertThrowsError(try SkinDefinition(json:Data(##"{"version":1,"name":"Bad","mascot":"../x.png"}"##.utf8)))
        XCTAssertThrowsError(try SkinDefinition(json:Data(##"{"version":1,"name":"Bad","colors":{"bg":"red"}}"##.utf8)))
        let skin=try SkinDefinition(json:Data(##"{"version":2,"name":"Mod","mode":"dark","colors":{"bg":"#ffffff","bg-card":"#ffffff"}}"##.utf8))
        XCTAssertTrue(skin.adjusted)
        XCTAssertTrue(skin.desktopLayout)
        XCTAssertGreaterThanOrEqual(SkinDefinition.contrast(skin.background,0xffffff),4.5)
    }
    // Reduced archive containing the user's exact EBT manifest, deflated,
    // and wrapper directories. Desktop assets are intentionally omitted.
    func testDeflatedEBTManifest()throws {
        let zip=try XCTUnwrap(Data(base64Encoded:"UEsDBBQAAAAAAOaNg10AAAAAAAAAAAAAAAAEAAAAZWJ0L1BLAwQUAAAAAADmjYNdAAAAAAAAAAAAAAAACwAAAGVidC9hc3NldHMvUEsDBBQAAAAIAOaNg11pOEMRtQEAANcEAAANAAAAZWJ0L3NraW4uanNvbn2UwXKjMAyG73mKDL0uGWNCgD3uTHvqsS8g24IwMXbGJplmOn33BRsIpE5PYH3SL1kSfG222+iKxjZaRX+39M9wVtBif4he/31EztBq4QwCzMlbGFh8h5u+dIO9M4jeLmebf9sdu1Z6ZLubRHtE9CFHbHHHrR31DCjR27/6Q6CCQVnX2un2z5291lFv/naxXEtt7D2Y1YPfC2GkJPspnNVxC40KE9sIZGA8FARItoAcjHAkyRJCDgvSqLO/60uvlxO6VOygu1gfRgkuBLUR6DMdyJ4lbA3iSvMxDg+MZ+mEO/z0qaqqKrBcmmPqAN8zWtAVSB0AURZZNYGzaVowN0dEAZCWDyQ+6utYIQqeZtkjX1yhSjnm9NFhrjXJ+46RoP4zJwGqHsVzlhJarMEyOd8fymwOtBfO0frWsYyzfB5wraUIXNeeGhWfQaEMTNfBeyMopwnhK4iixrd5WAFpixJ5hz51WlJGxIpDX6/qAqOe5QNb4pjbu9dfHO5LtB7QPTqwtQ62l6ni9To5+GQHHZONOj3L+DDwQPTUqx9O80d+hhoX3zjXymrpGjC++j/N4L/53vwHUEsBAhQDFAAAAAAA5o2DXQAAAAAAAAAAAAAAAAQAAAAAAAAAAAAQAP1BAAAAAGVidC9QSwECFAMUAAAAAADmjYNdAAAAAAAAAAAAAAAACwAAAAAAAAAAABAA/UEiAAAAZWJ0L2Fzc2V0cy9QSwECFAMUAAAACADmjYNdaThDEbUBAADXBAAADQAAAAAAAAAAAAAAgAFLAAAAZWJ0L3NraW4uanNvblBLBQYAAAAAAwADAKYAAAArAgAAAAA="))
        let skins=try SaveOwner.importSkinPackages(zip)
        XCTAssertEqual(skins.count,1)
        let skin=try XCTUnwrap(skins.first?.definition)
        XCTAssertEqual(skin.name,"EBT")
        XCTAssertEqual(skin.version,2)
        XCTAssertEqual(skin.background,0x0b0904)
        XCTAssertEqual(skin.card,0x151006)
        XCTAssertEqual(skin.accent,0xe6bc53)
        XCTAssertTrue(skin.desktopLayout)
        XCTAssertTrue(skin.usesNativeEBTLayout)
        let restored=try JSONDecoder().decode(SkinDefinition.self,from:JSONEncoder().encode(skin))
        XCTAssertTrue(restored.usesNativeEBTLayout)
    }
    func testDesktopEmbeddedBrandPNG()throws {
        let json=Data(#"{"version":2,"name":"EBT","brand":{"name":"EBT","logo":"logo.svg"}}"#.utf8)
        let png=Data([137,80,78,71,13,10,26,10])
        let svg=Data("<svg xmlns=\"http://www.w3.org/2000/svg\"><title>EBT</title><image href=\"data:image/png;base64,\(png.base64EncodedString())\" width=\"512\" height=\"512\"/></svg>".utf8)
        let archive=try SaveOwner.storedZIP([.init(name:"ebt/skin.json",bytes:json),.init(name:"ebt/logo.svg",bytes:svg)],limit:65536)
        let result=try XCTUnwrap(SaveOwner.importSkinPackages(archive).first)
        XCTAssertEqual(result.definition.brandLogo,"logo.svg")
        XCTAssertEqual(result.mascotPNG,png)
    }
    func testDesktopBrandPNGAndUnsafePaths()throws {
        let png=Data([137,80,78,71,13,10,26,10])
        let json=Data(#"{"version":2,"name":"Skin","brand":{"logo":"assets/logo.png"}}"#.utf8)
        let archive=try SaveOwner.storedZIP([.init(name:"skin.json",bytes:json),.init(name:"assets/logo.png",bytes:png)],limit:65536)
        XCTAssertEqual(try SaveOwner.importSkinPackages(archive).first?.mascotPNG,png)
        for path in ["../logo.png","/logo.png","https://example.com/logo.png","assets/../logo.svg"] {
            let manifest=try JSONSerialization.data(withJSONObject:["version":2,"name":"Skin","brand":["logo":path]])
            XCTAssertThrowsError(try SkinDefinition(json:manifest))
        }
        let external=Data(#"{"version":2,"name":"Skin","brand":{"logo":"logo.svg"}}"#.utf8)
        let svg=Data(#"<svg><image href="https://example.com/logo.png"/></svg>"#.utf8)
        let zip=try SaveOwner.storedZIP([.init(name:"skin.json",bytes:external),.init(name:"logo.svg",bytes:svg)],limit:65536)
        XCTAssertNil(try SaveOwner.importSkinPackages(zip).first?.mascotPNG)
    }
    func testExportedPaletteRoundTrip()throws {
        let data=try SkinDefinition.exportPalette(name:"Custom",mode:"dark",background:0x101010,card:0x202020,accent:0xeeeeee,button:0x33aaff)
        let skin=try SkinDefinition(json:data)
        XCTAssertEqual(skin.background,0x101010)
        XCTAssertEqual(skin.card,0x202020)
        XCTAssertEqual(skin.accent,0xeeeeee)
        XCTAssertEqual(skin.button,0x33aaff)
        let zip=try SaveOwner.storedZIP([.init(name:"skin.json",bytes:data)],limit:65536)
        XCTAssertEqual(try SaveOwner.importSkinPackages(zip).first?.definition,skin)
        let old=try SkinDefinition(json:Data(#"{"version":1,"name":"Old"}"#.utf8))
        XCTAssertNil(old.button)
        XCTAssertEqual(try JSONDecoder().decode(SkinDefinition.self,from:JSONEncoder().encode(old)),old)
    }
    func testOtherSkinsDoNotActivateEBTLayout()throws {
        let json=Data(##"{"version":2,"name":"EBT","mode":"dark","colors":{"bg-main":"#000000","bg-card":"#111111","skin-accent":"#39ff14"}}"##.utf8)
        XCTAssertFalse(try SkinDefinition(json:json).usesNativeEBTLayout)
    }
}
