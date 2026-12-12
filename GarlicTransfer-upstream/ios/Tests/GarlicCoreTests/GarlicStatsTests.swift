import Foundation
import XCTest
@testable import GarlicCore

final class GarlicStatsTests:XCTestCase {
    private let response = #"{"online_now":77,"op_stats":[{"done":"441582","failed":"2467","operation":"ppr_derive","rate":"99%","total":"444107"},{"done":"195393","failed":"7692","operation":"decrypt","rate":"96%","total":"207052"},{"done":"176584","failed":"5159","operation":"encrypt","rate":"97%","total":"183835"},{"done":"106200","failed":"5422","operation":"resign","rate":"95%","total":"112531"},{"done":"1486","failed":"1379","operation":"convert","rate":"51%","total":"2865"},{"done":"1216","failed":"959","operation":"createsave","rate":"55%","total":"2230"},{"done":"0","failed":"1409","operation":"reregion","rate":"0%","total":"1443"},{"done":"1250","failed":"0","operation":"retired_notice","rate":"100%","total":"1255"},{"done":"65","failed":"176","operation":"save-swap","rate":"26%","total":"241"},{"done":"0","failed":"38","operation":"quickcodes","rate":"0%","total":"38"}],"queued":11,"stats":{"done":923776,"failed":24701,"rate":"97%","spm":62.3,"total":955597},"timestamp":1796435133,"total_users":57174,"users_per_day":1748.3,"wau":12238,"weekly_jobs":178542,"workers_online":110}"#
    func testActualAPIResponse()throws {
        let result=try GarlicStatsSnapshot.parse(Data(response.utf8))
        XCTAssertEqual(result.queued,11)
        XCTAssertEqual(result.workersOnline,110)
        XCTAssertEqual(result.onlineNow,77)
        XCTAssertEqual(result.totalUsers,57174)
        XCTAssertEqual(result.usersPerDay,1748.3)
        XCTAssertEqual(result.wau,12238)
        XCTAssertEqual(result.weeklyJobs,178542)
        XCTAssertEqual(result.stats.spm,62.3)
        XCTAssertNil(result.saveSubmissionsPerMin)
        XCTAssertNil(result.pprSubmissionsPerMin)
        XCTAssertEqual(result.stats.total,955597)
        XCTAssertEqual(result.stats.rate,"97%")
        XCTAssertEqual(result.opStats.count,10)
        XCTAssertEqual(result.opStats.first?.totalCount,444107)
        XCTAssertEqual(result.opStats.first(where:{$0.operation=="reregion"})?.failedCount,1409)
        XCTAssertEqual(result.updatedAt.timeIntervalSince1970,1796435133)
        let cached=try GarlicStatsSnapshot.parse(JSONEncoder().encode(result))
        XCTAssertEqual(cached.stats.total,result.stats.total)
    }
    func testSubmissionRatesAndCacheRoundTrip()throws {
        let updated = #"{"free_queued":4,"free_running":23,"online_now":158,"op_stats":[{"done":"581792","failed":"2557","operation":"ppr_derive","rate":"99%","total":"584410"},{"done":"267274","failed":"12670","operation":"decrypt","rate":"95%","total":"281696"},{"done":"217485","failed":"7008","operation":"encrypt","rate":"96%","total":"225422"},{"done":"114848","failed":"5702","operation":"resign","rate":"95%","total":"121383"},{"done":"1493","failed":"1379","operation":"convert","rate":"51%","total":"2872"},{"done":"1235","failed":"1027","operation":"createsave","rate":"54%","total":"2307"},{"done":"1408","failed":"268","operation":"retired_notice","rate":"84%","total":"1682"},{"done":"0","failed":"1411","operation":"reregion","rate":"0%","total":"1445"},{"done":"69","failed":"178","operation":"save-swap","rate":"27%","total":"247"},{"done":"0","failed":"38","operation":"quickcodes","rate":"0%","total":"38"},{"done":"1","failed":"0","operation":"blacklist","rate":"100%","total":"1"}],"priority_queued":0,"priority_running":0,"queued":27,"stats":{"done":1185605,"failed":32238,"ppr_submissions_per_min":65.5,"rate":"97%","save_submissions_per_min":52.5,"spm":50.4,"total":1221503,"total_display":"1.22M"},"timestamp":1796615895,"total_users":64951,"users_per_day":2571.4,"wau":18000,"weekly_jobs":440698,"workers_online":44}"#
        let parsed=try GarlicStatsSnapshot.parse(Data(updated.utf8))
        XCTAssertEqual(parsed.saveSubmissionsPerMin,52.5)
        XCTAssertEqual(parsed.pprSubmissionsPerMin,65.5)
        XCTAssertEqual(parsed.stats.spm,50.4)
        XCTAssertEqual(parsed.queued,27)
        XCTAssertEqual(parsed.freeQueued,4)
        XCTAssertEqual(try TransferOracleQueueSnapshot.parse(Data(updated.utf8)).freeQueued,4)
        XCTAssertEqual(parsed.opStats.count,11)
        let cached=try GarlicStatsSnapshot.parse(JSONEncoder().encode(parsed))
        XCTAssertEqual(cached.saveSubmissionsPerMin,52.5)
        XCTAssertEqual(cached.freeQueued,4)
        XCTAssertEqual(cached.pprSubmissionsPerMin,65.5)
        let zero=updated.replacingOccurrences(of:"52.5",with:"0")
        XCTAssertEqual(try GarlicStatsSnapshot.parse(Data(zero.utf8)).saveSubmissionsPerMin,0)
        let invalid=updated.replacingOccurrences(of:"52.5",with:"-1")
        XCTAssertThrowsError(try GarlicStatsSnapshot.parse(Data(invalid.utf8)))
        let missing=updated.replacingOccurrences(of:"52.5",with:"null")
        XCTAssertNil(try GarlicStatsSnapshot.parse(Data(missing.utf8)).saveSubmissionsPerMin)
    }
    func testCompatibleNumericFormatsAndTopLevelRates()throws {
        var row=try XCTUnwrap(JSONSerialization.jsonObject(with:Data(response.utf8)) as? [String:Any])
        row["queued"]="250";row["free_queued"]="250";row["priority_queued"]=2
        row["timestamp"]="1796435133"
        row["save_submissions_per_min"]="12.5"
        var ops=try XCTUnwrap(row["op_stats"] as? [[String:Any]])
        ops[0]["done"]=441582
        row["op_stats"]=ops
        let bytes=try JSONSerialization.data(withJSONObject:row)
        let parsed=try GarlicStatsSnapshot.parse(bytes)
        XCTAssertEqual(parsed.freeQueued,250)
        XCTAssertEqual(parsed.priorityQueued,2)
        XCTAssertEqual(parsed.saveSubmissionsPerMin,12.5)
        XCTAssertEqual(parsed.opStats[0].doneCount,441582)
        XCTAssertEqual(try TransferOracleQueueSnapshot.parse(bytes).queued,250)
        row.removeValue(forKey:"stats")
        let partial=try JSONSerialization.data(withJSONObject:row)
        XCTAssertThrowsError(try GarlicStatsSnapshot.parse(partial))
        XCTAssertEqual(try TransferOracleQueueSnapshot.parse(partial).freeQueued,250)
        row["queued"]=true
        XCTAssertThrowsError(try TransferOracleQueueSnapshot.parse(JSONSerialization.data(withJSONObject:row)))
    }
    func testRejectInvalidResponse()throws {
        XCTAssertThrowsError(try GarlicStatsSnapshot.parse(Data("<html>Login</html>".utf8)))
        XCTAssertThrowsError(try GarlicStatsSnapshot.parse(Data(response.replacingOccurrences(of:"\"queued\":11",with:"\"queued\":-1").utf8)))
        XCTAssertThrowsError(try GarlicStatsSnapshot.parse(Data(response.replacingOccurrences(of:"\"done\":\"441582\"",with:"\"done\":\"bad\"").utf8)))
    }
}
