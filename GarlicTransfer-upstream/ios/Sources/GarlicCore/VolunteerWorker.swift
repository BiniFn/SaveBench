import Foundation

/// Some console FTP implementations return 226 for RNTO. It is provisional:
/// a fresh-session, byte-for-byte read-back is required before claiming success.
public enum VolunteerFTPRenameReply {
    public static func acceptsSource(_ code:Int)->Bool {code==350}
    public static func acceptsDestination(_ code:Int)->Bool {code==250 || code==226}
}

/// Probe a known fixed directory directly rather than requiring optional NLST.
public enum VolunteerFTPDirectoryReply {
    public enum Probe:Equatable,Sendable {case exists,tryCreate,reject}
    public static func probe(_ code:Int)->Probe {
        switch code {
        case 250:return .exists
        case 550:return .tryCreate
        default:return .reject
        }
    }
}

/// Official hosted worker release metadata. Newer releases trust the upstream
/// GitHub release digest; the reviewed minimum remains pinned.
public enum VolunteerWorkerRelease {
    public static let version = "v1.7.8"
    public static let size = 247848
    public static let sha256 = "19f6e0c59175631d5bddec6df02a0334d9d8186f8e1cee1c78aaa1da0ed50fbb"
    public static let loaderPort:UInt16 = 9021
    public static let killPort:UInt16 = 8088
    public static let personalPorts:[UInt16] = [9022,9023,9024]
    public static func requiredFreePorts(allowRecordedVolunteer:Bool=false)->[UInt16] {
        personalPorts+(allowRecordedVolunteer ? [] : [killPort])
    }
    public struct Payload:Equatable,Sendable {
        public let version:String
        public let size:Int
        public let sha256:String
        public var url:URL {
            URL(string:"https://github.com/earthonion/garlic-worker/releases/download/\(version)/garlic-worker-ps5.elf")!
        }
        public func matchesPayload(size:Int,digest:String,hasELFMagic:Bool)->Bool {
            size==self.size && digest==sha256 && hasELFMagic
        }
    }
    public static func latestPayload(_ data:Data)->Payload? {
        struct Release:Decodable {
            struct Asset:Decodable {
                let name:String,state:String,digest:String?,size:Int,browser_download_url:String
            }
            let tag_name:String
            let draft:Bool,prerelease:Bool
            let assets:[Asset]
        }
        guard data.count<=256*1024,
              let release=try? JSONDecoder().decode(Release.self,from:data),
              !release.draft,!release.prerelease,
              let candidate=components(release.tag_name),let minimum=components(version),
              !candidate.lexicographicallyPrecedes(minimum) else{return nil}
        let assets=release.assets.filter{$0.name=="garlic-worker-ps5.elf"}
        guard assets.count==1,let asset=assets.first,asset.state=="uploaded",
              (4...8*1024*1024).contains(asset.size),
              let digest=asset.digest,digest.range(of:#"\Asha256:[0-9a-f]{64}\z"#,options:.regularExpression) != nil else{return nil}
        let payload=Payload(version:release.tag_name,size:asset.size,sha256:String(digest.dropFirst(7)))
        guard asset.browser_download_url==payload.url.absoluteString else{return nil}
        if payload.version==version && (payload.size != size || payload.sha256 != sha256) {return nil}
        return payload
    }
    private static func components(_ tag:String)->[Int]? {
        guard tag.range(of:#"\Av(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\z"#,options:.regularExpression) != nil else{return nil}
        let values=tag.dropFirst().split(separator:".").compactMap{Int($0)}
        return values.count==3 ? values : nil
    }
}
/// Fixed, private-console paths. Backups and interrupted staging files stay
/// outside the live configuration directory listing; never delete old backups.
public enum VolunteerFTPPaths {
    public static let directory="/data/garlic"
    public static let config=directory+"/config.ini"
    public static let backups=directory+"/backups"
    public static func backup(_ id:UUID)->String {backups+"/config.ini.backup-"+id.uuidString.lowercased()}
    public static func staged(_ id:UUID)->String {backups+"/config.ini.pending-"+id.uuidString.lowercased()}
}
public struct VolunteerWorkerReceipt:Codable,Equatable,Sendable {
    public let ip:String
    public let hostID:String
    public var delivered:Bool
    // Optional for compatibility with receipts written before stop tracking.
    public var stopRequested:Bool? = nil
    public init(ip:String,hostID:String,delivered:Bool=false) {
        self.ip=ip;self.hostID=hostID.lowercased();self.delivered=delivered
    }
    public func conflicts(ip:String,hostID:String)->Bool {
        self.ip==ip || (!self.hostID.isEmpty && self.hostID==hostID.lowercased())
    }
    public func allowsEmergencyStop(ip:String,hostID:String)->Bool {
        delivered && self.ip==ip && self.hostID==hostID.lowercased()
    }
}

/** Credential-free settings merge snippet for the official volunteer worker. */
public struct VolunteerWorkerConfig:Equatable,Sendable {
    public let pollInterval:Int
    public let httpWorkers:Int
    public init(pollInterval:Int=60,httpWorkers:Int=1) {
        self.pollInterval=min(600,max(1,pollInterval))
        self.httpWorkers=min(8,max(1,httpWorkers))
    }
    public var settingsText:String {
        ["serverHost=garlicsaves.com","serverPort=80","connectionMode=http",
         "pollInterval=\(pollInterval)","httpConcurrentWorkers=\(httpWorkers)",
         "killPort=8088"].joined(separator:"\n")+"\n"
    }
}

public struct VolunteerFTPResult:Sendable {
    public enum Outcome:Sendable {case read,unchanged,created,updated}
    public let settings:VolunteerWorkerConfig
    public let outcome:Outcome
    public init(settings:VolunteerWorkerConfig,outcome:Outcome) {
        self.settings=settings
        self.outcome=outcome
    }
}

public enum VolunteerConfigError:LocalizedError {
    case invalid
    public var errorDescription:String? {"Unsupported or invalid existing worker configuration. No settings were applied."}
}
public extension VolunteerWorkerConfig {
    static func existingSettings(_ data:Data)throws->VolunteerWorkerConfig {
        let parsed=try parseExisting(data),values=parsed.values
        // Both upstream options set HTTP concurrency. The last one wins.
        let concurrencyKey=parsed.lines.reversed().compactMap{line->String? in
            let key=String(line.prefix(while:{$0 != "="}))
            return ["httpConcurrentWorkers","concurrentWorkers"].contains(key) ? key : nil
        }.first
        let poll=Int(values["pollInterval"] ?? "60")
        let workers=Int(concurrencyKey.flatMap{values[$0]} ?? "1")
        guard let poll,let workers,(1...600).contains(poll),(1...8).contains(workers) else{throw VolunteerConfigError.invalid}
        return VolunteerWorkerConfig(pollInterval:poll,httpWorkers:workers)
    }
    /// The editable settings snippet is deliberately credential-free. Only fields that
    /// this app can apply and verify through its existing FTP merge are accepted.
    static func editedSettings(_ text:String)throws->VolunteerWorkerConfig {
        let data=Data(text.utf8)
        let parsed=try parseExisting(data,allowMissingKey:true)
        let values=parsed.values
        let allowed:Set<String>=["serverHost","serverPort","connectionMode","pollInterval","httpConcurrentWorkers","killPort"]
        guard Set(values.keys).isSubset(of:allowed),
              let poll=Int(values["pollInterval"] ?? ""),
              let workers=Int(values["httpConcurrentWorkers"] ?? ""),
              (1...600).contains(poll),(1...8).contains(workers) else{throw VolunteerConfigError.invalid}
        return VolunteerWorkerConfig(pollInterval:poll,httpWorkers:workers)
    }
    static func permitsFTPKey(_ entered:String?,personalKey:String?)->Bool {
        guard let entered else{return true}
        return entered != personalKey
    }
    static func validWorkerKey(_ key:String)->Bool {
        (1...255).contains(key.utf8.count) && key != "changeme" &&
        key.utf8.allSatisfy{(33...126).contains($0)}
    }
    func newConfiguration(workerKey:String)throws->Data {
        guard Self.validWorkerKey(workerKey) else{throw VolunteerConfigError.invalid}
        let data=Data((settingsText+"workerKey="+workerKey+"\n").utf8)
        guard try Self.existingSettings(data)==self else{throw VolunteerConfigError.invalid}
        return data
    }
    func mergedExisting(_ data:Data,workerKey:String?=nil)throws->Data {
        if let workerKey {guard Self.validWorkerKey(workerKey) else{throw VolunteerConfigError.invalid}}
        let parsed=try Self.parseExisting(data,allowMissingKey:workerKey != nil)
        var lines=parsed.lines.filter{line in
            let key=line.split(separator:"=",maxSplits:1,omittingEmptySubsequences:false).first.map(String.init) ?? ""
            return key != "pollInterval" && key != "httpConcurrentWorkers" && !(workerKey != nil && key=="workerKey")
        }
        // The upstream parser accepts the last concurrency setting. Append after concurrentWorkers.
        while lines.last=="" {lines.removeLast()}
        if let workerKey {lines.append("workerKey="+workerKey)}
        lines += ["pollInterval=\(pollInterval)","httpConcurrentWorkers=\(httpWorkers)",""]
        let result=Data(lines.joined(separator:"\n").utf8)
        guard result.count<=4095,try Self.existingSettings(result)==self else{throw VolunteerConfigError.invalid}
        return result
    }
    private static func parseExisting(_ data:Data,allowMissingKey:Bool=false)throws->(lines:[String],values:[String:String]) {
        guard (1...4095).contains(data.count),let raw=String(data:data,encoding:.utf8),
              !raw.contains("\0") else{throw VolunteerConfigError.invalid}
        let normalized=raw.replacingOccurrences(of:"\r\n",with:"\n")
        guard !normalized.contains("\r") else{throw VolunteerConfigError.invalid}
        let lines=normalized.components(separatedBy:"\n")
        var values:[String:String]=[:]
        for line in lines where !line.isEmpty && !line.hasPrefix("#") && !line.hasPrefix(";") {
            let parts=line.split(separator:"=",maxSplits:1,omittingEmptySubsequences:false)
            guard parts.count==2 else{throw VolunteerConfigError.invalid}
            let key=String(parts[0]),value=String(parts[1]).trimmingCharacters(in:CharacterSet(charactersIn:" \t"))
            guard !key.isEmpty,key==key.trimmingCharacters(in:.whitespaces),values[key]==nil else{throw VolunteerConfigError.invalid}
            values[key]=value
        }
        guard (values["serverHost"] ?? "garlicsaves.com") == "garlicsaves.com",
              (values["serverPort"] ?? "80") == "80",
              ["http","0"].contains(values["connectionMode"] ?? "http"),
              (values["killPort"] ?? "8088") == "8088",
              allowMissingKey || validWorkerKey(values["workerKey"] ?? "") else{throw VolunteerConfigError.invalid}
        return (lines,values)
    }
}
