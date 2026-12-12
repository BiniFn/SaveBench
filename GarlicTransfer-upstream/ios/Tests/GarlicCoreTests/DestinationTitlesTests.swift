import XCTest
@testable import GarlicCore

final class DestinationTitlesTests:XCTestCase {
    func testRegionalCatalogue() {
        let catalog=RegionCatalog(tsv:"PPSA01284\t10000176\tUS\tReturnal\nPPSA01285\t10000176\tEU\tReturnal\nPPSA01286\t10000176\tJP\tリターナル\nPPSA01287\t10000176\tAS\tReturnal\nPPSA11111\t22\tEU\tOther\nPPSA22222\t10000176\tXX\tInvalid\nPPSA33333\t10000176\tEU\tAmbiguous\nPPSA33333\t23\tEU\tAmbiguous")
        XCTAssertEqual(catalog.entry(for:" ppsa01284 ")?.region,.us)
        XCTAssertEqual(catalog.alternatives(for:"PPSA01284").map(\.id),["PPSA01285","PPSA01286","PPSA01287"])
        XCTAssertEqual(catalog.alternatives(for:"PPSA01284").map(\.region),[.eu,.jp,.asia])
        XCTAssertTrue(catalog.alternatives(for:"PPSA99999").isEmpty)
        XCTAssertTrue(catalog.alternatives(for:"PPSA11111").isEmpty)
        XCTAssertNil(catalog.entry(for:"PPSA33333"))
    }
    func testSharedStorefrontsAreNotDuplicateDestinations() {
        let catalog=RegionCatalog(tsv:"PPSA01547\t10000730\tEU\tGrand Theft Auto VI\nPPSA29660\t10000730\tJP\tGrand Theft Auto VI\nPPSA38500\t10000730\tEU\tGrand Theft Auto VI",storefrontTSV:"PPSA01547\tUS,EU\nPPSA01547\tUS\nPPSA99999\tXX")
        XCTAssertEqual(catalog.entry(for:"PPSA01547")?.region,.eu)
        XCTAssertEqual(catalog.entry(for:"PPSA01547")?.storefronts,[.us,.eu])
        XCTAssertEqual(catalog.entry(for:"PPSA01547")?.displayRegions,[.us,.eu])
        XCTAssertEqual(catalog.alternatives(for:"PPSA01547").map(\.id),["PPSA38500","PPSA29660"])
        XCTAssertEqual(catalog.alternatives(for:"PPSA29660").filter{$0.id=="PPSA01547"}.count,1)
        XCTAssertEqual(catalog.entry(for:"PPSA38500")?.storefronts,[])
    }
    func testValidUniqueTitleIDs() {
        XCTAssertEqual(DestinationTitles.normalized(["ppsa01284"," PPSA01284 ","CUSA12345","123","PPSA01285"]),["PPSA01284","PPSA01285"])
    }
    func testDownloadedFallbackDoesNotDuplicateCatalogue() {
        XCTAssertEqual(DestinationTitles.localOnly(console:["PPSA01284"],downloaded:["ppsa01284","PPSA01285"]),["PPSA01285"])
    }
    func testSearchByNameAndIDKeepsRegionsSeparate() {
        let index=GameTitleIndex(tsv:"PPSA01284\tReturnal\nPPSA01285\tReturnal\nPPSA12345\tExample")
        let ids=["PPSA01285","PPSA12345","PPSA01284"]
        XCTAssertEqual(DestinationTitles.matching(ids,query:"returnal",index:index),["PPSA01284","PPSA01285"])
        XCTAssertEqual(DestinationTitles.matching(ids,query:"returnal 01285",index:index),["PPSA01285"])
        XCTAssertEqual(DestinationTitles.matching(["PPSA99999"],query:"99999",index:index),["PPSA99999"])
    }
}
