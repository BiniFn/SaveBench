import Foundation
import XCTest
@testable import GarlicCore

final class VolunteerWorkerTests:XCTestCase {
    func testFTPDirectoryProbeDoesNotRequireListing() {
        XCTAssertEqual(VolunteerFTPDirectoryReply.probe(250),.exists)
        XCTAssertEqual(VolunteerFTPDirectoryReply.probe(550),.tryCreate)
        for code in [125,150,226,257,350,421,425,450,500,501,502,530,553] {
            XCTAssertEqual(VolunteerFTPDirectoryReply.probe(code),.reject)
        }
    }
    func testFTPRenameReplies() {
        XCTAssertTrue(VolunteerFTPRenameReply.acceptsSource(350))
        XCTAssertFalse(VolunteerFTPRenameReply.acceptsSource(226))
        XCTAssertFalse(VolunteerFTPRenameReply.acceptsSource(250))
        XCTAssertTrue(VolunteerFTPRenameReply.acceptsDestination(250))
        XCTAssertTrue(VolunteerFTPRenameReply.acceptsDestination(226))
        for code in [150,350,425,426,450,550] {
            XCTAssertFalse(VolunteerFTPRenameReply.acceptsDestination(code))
        }
    }
    func testVolunteerPreflightPortsAndConfigPaths() {
        XCTAssertEqual(VolunteerWorkerRelease.requiredFreePorts(),[9022,9023,9024,8088])
        XCTAssertEqual(VolunteerWorkerRelease.requiredFreePorts(allowRecordedVolunteer:true),[9022,9023,9024])
        let id=UUID(uuidString:"12345678-1234-1234-1234-123456789abc")!
        XCTAssertEqual(VolunteerFTPPaths.config,"/data/garlic/config.ini")
        XCTAssertEqual(VolunteerFTPPaths.backup(id),"/data/garlic/backups/config.ini.backup-12345678-1234-1234-1234-123456789abc")
        XCTAssertEqual(VolunteerFTPPaths.staged(id),"/data/garlic/backups/config.ini.pending-12345678-1234-1234-1234-123456789abc")
    }
    func testAutomaticOfficialReleaseSelection()throws {
        func release(_ tag:String,_ digest:String?,size:Int=VolunteerWorkerRelease.size,draft:Bool=false,beta:Bool=false,state:String="uploaded",url:String?=nil,duplicate:Bool=false)throws->Data {
            var asset:[String:Any]=["name":"garlic-worker-ps5.elf","size":size,"state":state,"browser_download_url":url ?? "https://github.com/earthonion/garlic-worker/releases/download/\(tag)/garlic-worker-ps5.elf"]
            if let digest {asset["digest"]=digest}
            return try JSONSerialization.data(withJSONObject:["tag_name":tag,"draft":draft,"prerelease":beta,"assets":duplicate ? [asset,asset] : [asset]])
        }
        let digest="sha256:"+VolunteerWorkerRelease.sha256
        let baseline=try XCTUnwrap(VolunteerWorkerRelease.latestPayload(try release(VolunteerWorkerRelease.version,digest)))
        XCTAssertTrue(baseline.matchesPayload(size:VolunteerWorkerRelease.size,digest:VolunteerWorkerRelease.sha256,hasELFMagic:true))
        XCTAssertFalse(baseline.matchesPayload(size:1,digest:baseline.sha256,hasELFMagic:true))
        XCTAssertFalse(baseline.matchesPayload(size:baseline.size,digest:"bad",hasELFMagic:true))
        XCTAssertFalse(baseline.matchesPayload(size:baseline.size,digest:baseline.sha256,hasELFMagic:false))
        let newer=try XCTUnwrap(VolunteerWorkerRelease.latestPayload(try release("v1.8.0","sha256:"+String(repeating:"a",count:64),size:300000)))
        XCTAssertEqual(newer.version,"v1.8.0")
        XCTAssertEqual(newer.size,300000)
        XCTAssertEqual(newer.url.host,"github.com")
        for invalid in [
            try release("v1.7.7",digest),try release("v1.8.0-beta.1",digest),
            try release("v1.8.0",digest,draft:true),try release("v1.8.0",digest,beta:true),
            try release("v1.8.0",nil),try release("v1.8.0","sha256:bad"),
            try release("v1.8.0",digest,size:9*1024*1024),
            try release("v1.8.0",digest,state:"new"),try release("v1.8.0",digest,duplicate:true),
            try release("v1.8.0",digest,url:"https://example.com/worker.elf"),
            try release(VolunteerWorkerRelease.version,digest,size:1),
            try release(VolunteerWorkerRelease.version,"sha256:"+String(repeating:"a",count:64)),
            Data()
        ] {XCTAssertNil(VolunteerWorkerRelease.latestPayload(invalid))}
        XCTAssertEqual(VolunteerWorkerRelease.loaderPort,9021)
        XCTAssertEqual(VolunteerWorkerRelease.killPort,8088)
    }
    func testVolunteerConfigurationDefaultsAndBounds() {
        let config=VolunteerWorkerConfig()
        XCTAssertEqual(config.settingsText,"serverHost=garlicsaves.com\nserverPort=80\nconnectionMode=http\npollInterval=60\nhttpConcurrentWorkers=1\nkillPort=8088\n")
        let bounded=VolunteerWorkerConfig(pollInterval:0,httpWorkers:99)
        XCTAssertEqual(bounded.pollInterval,1)
        XCTAssertEqual(bounded.httpWorkers,8)
        XCTAssertEqual(VolunteerWorkerConfig(pollInterval:999,httpWorkers:0).pollInterval,600)
        XCTAssertEqual(VolunteerWorkerConfig(pollInterval:999,httpWorkers:0).httpWorkers,1)
        XCTAssertFalse(config.settingsText.contains("workerKey"))
    }
    func testOneSecondPollingWithEightHTTPWorkers()throws {
        let fast=VolunteerWorkerConfig(pollInterval:1,httpWorkers:8)
        XCTAssertEqual(fast.pollInterval,1)
        XCTAssertEqual(fast.httpWorkers,8)
        XCTAssertEqual(try VolunteerWorkerConfig.editedSettings(fast.settingsText),fast)
        let existing=Data("serverHost=garlicsaves.com\nserverPort=80\nworkerKey=example-test-key\npollInterval=1\nhttpConcurrentWorkers=8\n".utf8)
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(existing),fast)
        let merged=try fast.mergedExisting(Data("workerKey=example-test-key\npollInterval=60\nhttpConcurrentWorkers=1\n".utf8))
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(merged),fast)
        XCTAssertTrue(String(decoding:merged,as:UTF8.self).contains("workerKey=example-test-key"))
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(fast.newConfiguration(workerKey:"example-test-key")),fast)
        for invalid in [0,601] {
            let text=fast.settingsText.replacingOccurrences(of:"pollInterval=1\n",with:"pollInterval=\(invalid)\n")
            XCTAssertThrowsError(try VolunteerWorkerConfig.editedSettings(text))
            XCTAssertThrowsError(try VolunteerWorkerConfig.existingSettings(Data((text+"workerKey=example-test-key\n").utf8)))
        }
    }
    func testExistingConfigurationMergePreservesWorkerKeyAndOtherSettings()throws {
        let original=Data("workerKey=example-test-key\n# keep\nconcurrentWorkers=3\nhttpConcurrentWorkers=1\npollInterval=60\nworkDir=/data/garlic/work\n".utf8)
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(original),VolunteerWorkerConfig())
        let reversed=Data("workerKey=example-test-key\nhttpConcurrentWorkers=1\nconcurrentWorkers=3\n".utf8)
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(reversed).httpWorkers,3)
        let updated=VolunteerWorkerConfig(pollInterval:120,httpWorkers:2)
        let merged=try updated.mergedExisting(original)
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(merged),updated)
        let text=String(decoding:merged,as:UTF8.self)
        XCTAssertTrue(text.contains("workerKey=example-test-key"))
        XCTAssertTrue(text.contains("workDir=/data/garlic/work"))
        XCTAssertTrue(text.contains("# keep"))
        XCTAssertThrowsError(try updated.mergedExisting(Data("workerKey=x\nkillPort=9999\n".utf8)))
        XCTAssertThrowsError(try updated.mergedExisting(Data("pollInterval=60\n".utf8)))
        XCTAssertThrowsError(try updated.mergedExisting(Data("workerKey=x\nworkerKey=y\n".utf8)))
    }
    func testEditableVolunteerSettings()throws {
        let original=VolunteerWorkerConfig(pollInterval:60,httpWorkers:1)
        XCTAssertEqual(try VolunteerWorkerConfig.editedSettings(original.settingsText),original)
        let edited=original.settingsText.replacingOccurrences(of:"pollInterval=60",with:"pollInterval=45").replacingOccurrences(of:"httpConcurrentWorkers=1",with:"httpConcurrentWorkers=2")
        XCTAssertEqual(try VolunteerWorkerConfig.editedSettings(edited),VolunteerWorkerConfig(pollInterval:45,httpWorkers:2))
        for invalid in [edited+"workerKey=example-key\n",edited+"workDir=/other\n",edited+"pollInterval=90\n",edited.replacingOccurrences(of:"pollInterval=45",with:"pollInterval=0"),edited.replacingOccurrences(of:"killPort=8088",with:"killPort=9999"),edited.replacingOccurrences(of:"serverHost=garlicsaves.com",with:"serverHost=other"),edited.replacingOccurrences(of:"httpConcurrentWorkers=2",with:"httpConcurrentWorkers=9")] {
            XCTAssertThrowsError(try VolunteerWorkerConfig.editedSettings(invalid))
        }
    }
    func testOfficialWebsiteConfiguration()throws {
        let official=Data("serverHost=garlicsaves.com\nserverPort=80\nworkerKey=example-volunteer-key\npollInterval=30\n".utf8)
        let parsed=try VolunteerWorkerConfig.existingSettings(official)
        XCTAssertEqual(parsed.pollInterval,30)
        XCTAssertEqual(parsed.httpWorkers,1)
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(parsed.mergedExisting(official)),parsed)
    }
    func testFTPSetupRejectsCurrentPersonalWorkerKey() {
        XCTAssertFalse(VolunteerWorkerConfig.permitsFTPKey("example-personal",personalKey:"example-personal"))
        XCTAssertTrue(VolunteerWorkerConfig.permitsFTPKey("example-volunteer",personalKey:"example-personal"))
        XCTAssertTrue(VolunteerWorkerConfig.permitsFTPKey("example-volunteer",personalKey:nil))
        XCTAssertTrue(VolunteerWorkerConfig.permitsFTPKey(nil,personalKey:"example-personal"))
    }
    func testFirstTimeVolunteerConfiguration()throws {
        let config=VolunteerWorkerConfig(pollInterval:120,httpWorkers:1)
        let fresh=try config.newConfiguration(workerKey:"example-volunteer-key")
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(fresh),config)
        XCTAssertTrue(String(decoding:fresh,as:UTF8.self).contains("workerKey=example-volunteer-key"))
        let defaultConfig=Data("serverHost=garlicsaves.com\nworkerKey=changeme\n# preserve\n".utf8)
        let merged=try config.mergedExisting(defaultConfig,workerKey:"example-volunteer-key")
        XCTAssertEqual(try VolunteerWorkerConfig.existingSettings(merged),config)
        XCTAssertTrue(String(decoding:merged,as:UTF8.self).contains("# preserve"))
        XCTAssertFalse(String(decoding:merged,as:UTF8.self).contains("changeme"))
        XCTAssertThrowsError(try config.newConfiguration(workerKey:"a\nserverHost=other"))
        XCTAssertThrowsError(try config.newConfiguration(workerKey:"changeme"))
        XCTAssertThrowsError(try config.mergedExisting(Data("serverHost=other\n".utf8),workerKey:"example"))
    }
    func testVolunteerStopRequestPersistsAndOlderReceiptsDecode()throws {
        let old=Data(#"{"ip":"192.168.1.10","hostID":"abcdef","delivered":true}"#.utf8)
        var receipt=try JSONDecoder().decode(VolunteerWorkerReceipt.self,from:old)
        XCTAssertNil(receipt.stopRequested)
        XCTAssertTrue(receipt.delivered)
        receipt.stopRequested=true
        let restored=try JSONDecoder().decode(VolunteerWorkerReceipt.self,from:JSONEncoder().encode(receipt))
        XCTAssertEqual(restored,receipt)
        XCTAssertEqual(restored.stopRequested,true)
        XCTAssertTrue(restored.allowsEmergencyStop(ip:"192.168.1.10",hostID:"abcdef"))
    }
    func testReceiptPreventsCrossConsoleStop()throws {
        var receipt=VolunteerWorkerReceipt(ip:"192.168.1.10",hostID:"ABCDEF")
        XCTAssertTrue(receipt.conflicts(ip:"192.168.1.10",hostID:"other"))
        XCTAssertTrue(receipt.conflicts(ip:"192.168.1.12",hostID:"abcdef"))
        XCTAssertFalse(receipt.conflicts(ip:"192.168.1.12",hostID:"other"))
        XCTAssertFalse(receipt.allowsEmergencyStop(ip:"192.168.1.10",hostID:"abcdef"))
        receipt.delivered=true
        XCTAssertTrue(receipt.allowsEmergencyStop(ip:"192.168.1.10",hostID:"ABCDEF"))
        XCTAssertFalse(receipt.allowsEmergencyStop(ip:"192.168.1.12",hostID:"abcdef"))
        XCTAssertFalse(receipt.allowsEmergencyStop(ip:"192.168.1.10",hostID:"other"))
        XCTAssertEqual(try JSONDecoder().decode(VolunteerWorkerReceipt.self,from:JSONEncoder().encode(receipt)),receipt)
    }
}
