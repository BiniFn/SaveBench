import XCTest
@testable import GarlicCore

final class SaveGameGroupingTests:XCTestCase {
    struct Entry {let title:String;let name:String;let date:Date?}
    func testGroupingSearchAndNewestFirst() {
        let first=Entry(title:"PPSA00001",name:"old",date:Date(timeIntervalSince1970:1))
        let second=Entry(title:"PPSA00001",name:"new",date:Date(timeIntervalSince1970:2))
        let other=Entry(title:"PPSA00002",name:"other",date:nil)
        let input=[first,second,other]
        func group(_ search:String)->[SaveGameGroup<Entry>] {
            SaveGameGrouping.groups(input,key:{$0.title},title:{$0=="PPSA00001" ? "Example Game" : "Unknown game"},date:{$0.date},search:search,values:{[$0.name]})
        }
        XCTAssertEqual(group("").count,2)
        XCTAssertEqual(group("example").first?.entries.map(\.name),["new","old"])
        XCTAssertEqual(group("PPSA00002").first?.entries.map(\.name),["other"])
        XCTAssertEqual(group("example new").first?.entries.map(\.name),["new"])
    }
    func testImportSessionsDoNotMergeWithQueueBatch() {
        let first=UUID(),second=UUID(),batch=UUID(),id=UUID()
        XCTAssertEqual(SaveGameGrouping.sessionKey(id:id,importSession:first,batch:batch,originalSelection:nil),SaveGameGrouping.sessionKey(id:UUID(),importSession:first,batch:batch,originalSelection:nil))
        XCTAssertNotEqual(SaveGameGrouping.sessionKey(id:id,importSession:first,batch:batch,originalSelection:nil),SaveGameGrouping.sessionKey(id:id,importSession:second,batch:batch,originalSelection:nil))
        XCTAssertEqual(SaveGameGrouping.sessionKey(id:id,importSession:nil,batch:batch,originalSelection:nil),batch.uuidString+":imported")
        XCTAssertNotEqual(SaveGameGrouping.sessionKey(id:id,importSession:nil,batch:batch,originalSelection:"a"),SaveGameGrouping.sessionKey(id:id,importSession:nil,batch:batch,originalSelection:"b"))
    }
    func testRegionNamesUseDestinationAndKeepSlotLabel() {
        XCTAssertEqual(SaveGameGrouping.regionLabel("Game_ppsa12345_slot01.zip",source:"PPSA12345",target:"PPSA54321"),"Game_PPSA54321_slot01.zip")
        XCTAssertEqual(SaveGameGrouping.regionLabel("slot01.zip",source:"PPSA12345",target:"PPSA54321"),"PPSA54321 - slot01.zip")
        XCTAssertEqual(SaveGameGrouping.regionLabel("PPSA12345.zip",source:"PPSA12345",target:"PPSA54321"),"PPSA54321.zip")
        XCTAssertEqual(SaveGameGrouping.regionResultFilename(label:"PPSA54321 - slot01.zip",target:"PPSA54321",operation:.encrypt),"PPSA54321-slot01-encrypt.zip")
        XCTAssertNil(SaveGameGrouping.regionResultFilename(label:"slot",target:"../bad",operation:.encrypt))
        XCTAssertNil(SaveGameGrouping.regionResultFilename(label:"slot",target:"PPSA54321",operation:.decrypt))
        let long=SaveGameGrouping.regionResultFilename(label:String(repeating:"🎮",count:100),target:"PPSA54321",operation:.resign)!
        XCTAssertLessThan(long.utf8.count,255)
    }
    func testGroupMenuIdentityAndAvailabilityAfterDeletingEarlierDates() {
        let first=Set((0..<8).map{_ in UUID()})
        let second=Set((0..<8).map{_ in UUID()})
        let third=Set((0..<4).map{_ in UUID()})
        let all=first.union(second).union(third)
        func state(_ key:String,_ ids:Set<UUID>,_ eligible:Set<UUID>,_ deletable:Set<UUID>,busy:Bool=false)->SaveGroupActionState {
            SaveGroupActionState(key:key,ids:ids,eligible:eligible,deletable:deletable,queueEnabled:!busy,deleteEnabled:!busy)
        }
        let initial=state("first",first,all,all)
        let next=state("second",second,second.union(third),second.union(third))
        let remaining=state("third",third,third,third)
        XCTAssertEqual(initial.queueCount,8)
        XCTAssertEqual(next.queueCount,8)
        XCTAssertEqual(remaining.queueCount,4)
        XCTAssertNotEqual(initial,next)
        XCTAssertNotEqual(next,remaining)
        XCTAssertTrue(remaining.canQueue)
        XCTAssertTrue(remaining.canDelete)
        let busy=state("third",third,third,third,busy:true)
        XCTAssertNotEqual(remaining,busy)
        XCTAssertFalse(busy.canQueue)
        XCTAssertFalse(busy.canDelete)
        let protected=state("third",third,[],[])
        XCTAssertNotEqual(remaining,protected)
        XCTAssertEqual(protected.queueCount,0)
        XCTAssertFalse(protected.canQueue)
        XCTAssertFalse(protected.canDelete)
        let partlyProtected=state("third",third,third,Set(third.dropFirst()))
        XCTAssertTrue(partlyProtected.canQueue)
        XCTAssertFalse(partlyProtected.canDelete)
        let empty=state("third",[],third,third)
        XCTAssertFalse(empty.canDelete)
        XCTAssertFalse(empty.canQueue)
    }
    func testTitleLineage() {
        let parent=[3:2,2:1,4:3,5:6,6:5]
        let original=[1:"ppsa00001"]
        let target=[4:"PPSA00002"]
        func title(_ id:Int)->String? {
            SaveGameGrouping.resolve(id,target:{target[$0]},parent:{parent[$0]},original:{original[$0]})
        }
        XCTAssertEqual(title(3),"PPSA00001")
        XCTAssertEqual(title(4),"PPSA00002")
        XCTAssertNil(title(5))
        XCTAssertNil(title(7))
        XCTAssertNil(SaveGameGrouping.titleID("unverified"))
    }
}
