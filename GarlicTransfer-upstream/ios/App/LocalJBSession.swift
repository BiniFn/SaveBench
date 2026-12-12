import Foundation
import Dispatch
import Darwin
import CryptoKit
import GarlicCore

struct LocalJBConfiguration:Equatable,Sendable {
    let ip:String
    let hostID:String
    let manual:Bool
    let limit:String
    let loaderPort:UInt16
    let autoDeploy:Bool
    var experimental:Bool=false
    static var saved:Self? {
        let d=UserDefaults.standard
        let ip=d.string(forKey:"localJBWorkerIP") ?? "",host=d.string(forKey:"localJBWorkerHostID") ?? ""
        let limit=d.string(forKey:"maximumJBFirmware") ?? JBFirmware.defaultLimit
        let manual=d.bool(forKey:"localJBWorkerManual")
        guard let peer=IPv4DiscoveryScope.parse(ip),IPv4DiscoveryScope.isPrivate(peer),manual || !host.isEmpty,
              JBFirmware.eligible(d.string(forKey:"localJBWorkerFirmware") ?? "",limit:limit) else{return nil}
        let port=d.object(forKey:"localJBLoaderPort")==nil ? 9021 : d.integer(forKey:"localJBLoaderPort")
        guard let loader=UInt16(exactly:port),loader>0 else{return nil}
        return Self(ip:ip,hostID:host,manual:manual,limit:limit,loaderPort:loader,autoDeploy:d.object(forKey:"localJBAutoDeploy") as? Bool ?? true,experimental:(d.object(forKey:"localJBExperimentalHelper") as? Bool ?? true) && LocalJBSession.experimentalAvailable)
    }
}
private enum LocalConnectError:LocalizedError {
    case refused(UInt16), transient(UInt16,Int32)
    var errorDescription:String? {switch self {
    case .refused(let port):return "Local PS5 port \(port) is not listening."
    case .transient(let port,let code):return "Local PS5 port \(port): \(String(cString:strerror(code))) (errno \(code))."
    }}
    static func transport(_ port:UInt16,_ code:Int32)->Error {
        if code==ECONNREFUSED {return Self.refused(port)}
        if [EHOSTDOWN,EHOSTUNREACH,ENETUNREACH,ETIMEDOUT].contains(code) {return Self.transient(port,code)}
        return NativePairing.error("Local connect port \(port)",code)
    }
}
struct LocalJBPortResult:Identifiable,Sendable {
    let port:UInt16
    let service:String
    let passed:Bool
    let detail:String
    var firmware:String?=nil
    var helperVersion:String?=nil
    var id:String {"\(port)-\(service)"}
}
final class LocalJBSession:@unchecked Sendable {
    private struct ExperimentalManifest:Decodable {
        let version:String,bytes:Int,sha256:String
    }
    static var experimentalAvailable:Bool {
        (try? experimentalHelperBytes()) != nil
    }
    private static func experimentalHelperBytes()throws->Data {
        guard let url=Bundle.main.url(forResource:"garlic-local-worker-experimental",withExtension:"elf"),
              let manifestURL=Bundle.main.url(forResource:"garlic-local-worker-experimental",withExtension:"json") else{throw WorkerError.invalid("Experimental helper is not included in this build.")}
        let manifest=try JSONDecoder().decode(ExperimentalManifest.self,from:Data(contentsOf:manifestURL))
        let bytes=try Data(contentsOf:url)
        let hash=SHA256.hash(data:bytes).map{String(format:"%02x",$0)}.joined()
        guard manifest.version=="v1.7.5-local-ios3",bytes.count==manifest.bytes,(4096...2*1024*1024).contains(bytes.count),bytes.starts(with:[0x7f,0x45,0x4c,0x46]),hash==manifest.sha256 else{throw WorkerError.invalid("Experimental helper integrity check failed.")}
        return bytes
    }
    private static func reportedFirmware(_ hello:[String:Any])->String? {
        guard let raw=hello["firmware"] as? String,raw.utf8.count<=5,let version=JBFirmware(raw),version.description==raw else{return nil}
        return version.description
    }
    private static func reportedVersion(_ hello:[String:Any])->String? {
        guard let raw=hello["helper_version"] as? String,!raw.isEmpty,raw.utf8.count<=48,
              raw.utf8.allSatisfy({(48...57).contains($0)||(65...90).contains($0)||(97...122).contains($0)||$0==45||$0==46||$0==95}) else{return nil}
        return raw
    }
    static func bundledHelperStatus(experimental:Bool=false) -> (Bool,String) {
        do {
            _ = try experimental ? experimentalHelperBytes() : bundledHelperBytes()
            return (true,experimental ? "Experimental helper manifest and SHA-256 match" : "Bundled helper size and SHA-256 match")
        } catch {return (false,error.localizedDescription)}
    }
    private struct PersonalHelperManifest:Decodable {
        let upstream_revision:String,process_name:String,bytes:Int,sha256:String
    }
    private static func bundledHelperBytes() throws -> Data {
        guard let url=Bundle.main.url(forResource:"garlic-local-worker",withExtension:"elf") else{throw WorkerError.invalid("Local helper is missing from this build.")}
        let bytes=try Data(contentsOf:url)
        let hash=SHA256.hash(data:bytes).map{String(format:"%02x",$0)}.joined()
        if let manifestURL=Bundle.main.url(forResource:"garlic-local-worker",withExtension:"json") {
            let manifest=try JSONDecoder().decode(PersonalHelperManifest.self,from:Data(contentsOf:manifestURL))
            guard manifest.upstream_revision=="dad7aa1d01efaa408ffa85910e44985a1c5a0b11",
                  manifest.process_name=="GarlicLocal.elf",
                  (4096...2*1024*1024).contains(bytes.count),bytes.count==manifest.bytes,
                  bytes.starts(with:[0x7f,0x45,0x4c,0x46]),hash==manifest.sha256,
                  bytes.range(of:Data("GarlicLocal.elf".utf8)) != nil else{throw WorkerError.invalid("Local helper checksum mismatch.")}
        } else {
            // The unmodified upstream binary remains accepted for builds without the renamed helper.
            guard bytes.count==230672,hash=="69d553d2c24a9152bfed9e7dcdb843c85ff63748043f7f60aaf5b41e08740f4d" else{throw WorkerError.invalid("Local helper checksum mismatch.")}
        }
        return bytes
    }
    // Discovery never sends jobs, keys, save data or payloads.
    // Only a valid PS5 worker greeting counts; an open TCP socket alone does not.
    static func discoverWorkers(manualIP:String?,cachedIP:String?,sonyIPs:[String])throws->(addresses:[String],attempted:Int,firmwares:[String:String]) {
        let (local,mask)=try LANDiscovery.wifi()
        let manual=manualIP.flatMap(IPv4DiscoveryScope.parse)
        if manualIP != nil && manual == nil {throw WorkerError.invalid("Enter a valid PS5 IPv4 address.")}
        let targets=IPv4DiscoveryScope.workerTargets(local:local,mask:mask,manual:manual,preferred:cachedIP.flatMap(IPv4DiscoveryScope.parse),discovered:sonyIPs.compactMap(IPv4DiscoveryScope.parse))
        guard !targets.isEmpty else{throw WorkerError.invalid("No eligible private Wi-Fi addresses to check.")}
        let lanes=min(16,targets.count)
        let lock=NSLock()
        var matches:[UInt32]=[]
        var firmwares:[String:String]=[:]
        DispatchQueue.concurrentPerform(iterations:lanes){lane in
            for index in stride(from:lane,to:targets.count,by:lanes) {
                let target=targets[index]
                let ip=IPv4DiscoveryScope.text(target)
                let session=LocalJBSession(configuration:.init(ip:ip,hostID:"",manual:true,limit:JBFirmware.defaultLimit,loaderPort:9021,autoDeploy:false))
                do {
                    let fd=try session.connect(9023,deadline:Date().addingTimeInterval(manualIP == nil ? 1 : 4))
                    defer{Darwin.close(fd)}
                    let hello=try session.greeting(fd,deadline:Date().addingTimeInterval(2))
                    lock.lock();matches.append(target);if let firmware=Self.reportedFirmware(hello){firmwares[ip]=firmware};lock.unlock()
                }catch {continue}
            }
        }
        return (matches.sorted().map(IPv4DiscoveryScope.text),targets.count,firmwares)
    }
    static func diagnostics(ip:String,loaderPort:UInt16)throws->[LocalJBPortResult] {
        let (local,mask)=try LANDiscovery.wifi()
        guard let peer=IPv4DiscoveryScope.parse(ip),IPv4DiscoveryScope.allowed(peer,local:local,mask:mask) else {
            throw WorkerError.invalid("Enter a private PS5 IPv4 address on the same Wi-Fi subnet.")
        }
        let session=LocalJBSession(configuration:.init(ip:ip,hostID:"",manual:true,limit:JBFirmware.defaultLimit,loaderPort:loaderPort,autoDeploy:false))
        let services:[(UInt16,String)]=[(loaderPort,"Payload listener"),(9022,"Local Oracle"),(9023,"Local worker"),(9024,"Helper shutdown")]
        return services.map { port,service in
            let started=Date()
            func result(_ passed:Bool,_ detail:String,firmware:String?=nil,version:String?=nil)->LocalJBPortResult {
                let timed=detail+" (\(Int(Date().timeIntervalSince(started)*1000)) ms)"
                TesterDiagnosticsStore.emit("TCP \(port) \(service): \(passed ? "PASS" : "NOT VERIFIED") — "+timed)
                return LocalJBPortResult(port:port,service:service,passed:passed,detail:timed,firmware:firmware,helperVersion:version)
            }
            do {
                let end=Date().addingTimeInterval(4)
                let fd=try session.connect(port,deadline:end)
                defer {Darwin.close(fd)}
                if service=="Local worker" {
                    let hello=try session.greeting(fd,deadline:end)
                    let caps=(hello["capabilities"] as? [String] ?? []).filter{$0.utf8.count<=48 && $0.utf8.allSatisfy{(48...57).contains($0)||(65...90).contains($0)||(97...122).contains($0)||$0==95||$0==45}}.prefix(12).joined(separator:", ")
                    let firmware=Self.reportedFirmware(hello),version=Self.reportedVersion(hello)
                    return result(true,"garlic-local-v1 / ps5; firmware: "+(firmware ?? "not reported")+"; helper: "+(version ?? "legacy/unknown")+"; capabilities: "+(caps.isEmpty ? "none advertised" : caps),firmware:firmware,version:version)
                }
                return result(true,"TCP reachable (service identity not verified)")
            } catch {
                return result(false,error.localizedDescription)
            }
        }
    }
    /// Volunteer setup must show free conflict ports as passing, unlike
    /// personal diagnostics where reachable helper services are expected.
    static func volunteerDiagnostics(ip:String,loaderPort:UInt16)throws->[LocalJBPortResult] {
        let (local,mask)=try LANDiscovery.wifi()
        guard let peer=IPv4DiscoveryScope.parse(ip),IPv4DiscoveryScope.allowed(peer,local:local,mask:mask) else {
            throw WorkerError.invalid("Enter a private PS5 IPv4 address on the same Wi-Fi subnet.")
        }
        let session=LocalJBSession(configuration:.init(ip:ip,hostID:"",manual:true,limit:JBFirmware.defaultLimit,loaderPort:loaderPort,autoDeploy:false))
        let services:[(UInt16,String,Bool)]=[(loaderPort,"Payload listener",false)]+VolunteerWorkerRelease.requiredFreePorts().map {
            ($0,$0==VolunteerWorkerRelease.killPort ? "Volunteer emergency stop" : "Personal helper port",true)
        }
        return services.map { port,service,mustBeFree in
            do {
                let fd=try session.connect(port,deadline:Date().addingTimeInterval(4))
                Darwin.close(fd)
                return .init(port:port,service:service,passed: !mustBeFree,detail:mustBeFree ? "Port occupied. Stop the existing worker before contributing." : "TCP reachable (service identity not verified)")
            } catch LocalConnectError.refused(_) {
                return .init(port:port,service:service,passed:mustBeFree,detail:mustBeFree ? "Port is free." : "Start the payload loader on your PS5 and check the connection again.")
            } catch {
                return .init(port:port,service:service,passed:false,detail:"Port availability not verified.")
            }
        }
    }
    let configuration:LocalJBConfiguration
    private let lock=NSLock()
    private var ownedInstance:String?
    init(configuration:LocalJBConfiguration){self.configuration=configuration}
    private func background<T:Sendable>(_ work:@escaping @Sendable ()throws->T)async throws->T {
        try await BlockingIO.run(work)
    }
    private func verifyConsole()throws {
        // Direct mode uses a user-confirmed IP and firmware, not Sony discovery.
        // connect() independently enforces the private Wi-Fi subnet on every connection.
        if configuration.manual {return}
        let found=try LANDiscovery.scan(manualIP:configuration.ip,cachedIP:nil,responseWindow:6)
        guard let console=found.first,console.info.hostID.caseInsensitiveCompare(configuration.hostID) == .orderedSame,
              JBFirmware.eligible(console.info.firmware,limit:configuration.limit) else{throw WorkerError.invalid("The selected JB PS5 is offline, changed identity, or exceeds the firmware limit.")}
    }
    private func connect(_ port:UInt16,deadline:Date)throws->Int32 {
        try BlockingIO.checkCancellation()
        let (local,mask)=try LANDiscovery.wifi()
        guard let peer=IPv4DiscoveryScope.parse(configuration.ip),IPv4DiscoveryScope.allowed(peer,local:local,mask:mask) else{throw WorkerError.invalid("Connect to the same private Wi-Fi network as the JB PS5.")}
        let fd=try NativePairing.socket(false)
        do {
            var one:Int32=1
            guard setsockopt(fd,SOL_SOCKET,SO_NOSIGPIPE,&one,socklen_t(MemoryLayout<Int32>.size))==0 else{throw NativePairing.error("SO_NOSIGPIPE")}
            try NativePairing.nonblocking(fd)
            var target=NativePairing.address(peer,port:port)
            let rc=withUnsafePointer(to:&target){p in p.withMemoryRebound(to:sockaddr.self,capacity:1){Darwin.connect(fd,$0,socklen_t(MemoryLayout<sockaddr_in>.size))}}
            if rc != 0 {
                let error=errno
                if error==ECONNREFUSED{throw LocalConnectError.refused(port)}
                guard error==EINPROGRESS else{throw LocalConnectError.transport(port,error)}
                while true {
                    try BlockingIO.checkCancellation()
                    guard Date()<deadline else{throw LocalConnectError.transient(port,ETIMEDOUT)}
                    var p=pollfd(fd:fd,events:Int16(POLLOUT),revents:0)
                    let n=Darwin.poll(&p,1,100)
                    if n<0 {if errno==EINTR{continue};throw NativePairing.error("Local poll")}
                    if n==0{continue}
                    var failure:Int32=0,size=socklen_t(MemoryLayout<Int32>.size)
                    guard getsockopt(fd,SOL_SOCKET,SO_ERROR,&failure,&size)==0 else{throw NativePairing.error("Local socket status")}
                    if failure==ECONNREFUSED{throw LocalConnectError.refused(port)}
                    guard failure==0 else{throw LocalConnectError.transport(port,failure)}
                    break
                }
            }
            return fd
        }catch{Darwin.close(fd);throw error}
    }
    private func message(_ fd:Int32,deadline:Date,max:Int=65536)throws->[String:Any] {
        let header=try NativePairing.read(fd,count:4,deadline:deadline)
        let count=header.reduce(0){($0<<8)|Int($1)}
        guard (1...max).contains(count) else{throw WorkerError.invalid("Invalid local helper frame length.")}
        let data=try NativePairing.read(fd,count:count,deadline:deadline)
        guard let value=try JSONSerialization.jsonObject(with:data) as? [String:Any] else{throw WorkerError.invalid("Invalid local helper JSON.")}
        return value
    }
    private func send(_ fd:Int32,_ value:[String:Any],deadline:Date)throws {
        let data=try JSONSerialization.data(withJSONObject:value)
        guard (1...8191).contains(data.count) else{throw WorkerError.invalid("Local helper request exceeds frame limit.")}
        var size=UInt32(data.count).bigEndian
        var frame=withUnsafeBytes(of:&size){Data($0)}
        frame.append(data)
        try NativePairing.send(fd,data:frame,deadline:deadline)
    }
    private func greeting(_ fd:Int32,deadline:Date)throws->[String:Any] {
        let hello=try message(fd,deadline:deadline,max:8192)
        guard hello["type"] as? String=="hello",hello["protocol"] as? String=="garlic-local-v1",hello["platform"] as? String=="ps5" else{throw WorkerError.invalid("Incompatible local PS5 helper.")}
        return hello
    }
    private func instance(_ hello:[String:Any])->String? {
        guard let capabilities=hello["capabilities"] as? [String],capabilities.contains("shutdown"),
              hello["shutdown_port"] as? Int==9024,let id=hello["instance_id"] as? String,
              id.utf8.count==32,id.utf8.allSatisfy({(48...57).contains($0)||(97...102).contains($0)}) else{return nil}
        return id
    }
    private func deploy()throws {
        guard configuration.autoDeploy else{throw WorkerError.invalid("Start the PS5 helper manually or enable automatic deployment.")}
        let bytes=try configuration.experimental ? Self.experimentalHelperBytes() : Self.bundledHelperBytes()
        TesterDiagnosticsStore.emit("Local helper startup: bundled helper verified; connecting to configured payload listener")
        let fd=try connect(configuration.loaderPort,deadline:Date().addingTimeInterval(5))
        defer{Darwin.close(fd)}
        try NativePairing.send(fd,data:bytes,deadline:Date().addingTimeInterval(30))
        guard Darwin.shutdown(fd,SHUT_WR)==0 else{throw NativePairing.error("Finish helper delivery")}
        TesterDiagnosticsStore.emit("Local helper startup: helper bytes sent; execution is not confirmed until a compatible worker greeting arrives")
    }
    // Explicit volunteer operations; never used by auto-deployment or discovery.
    private func requireVolunteerPortsFree(allowRecordedVolunteer:Bool=false)throws {
        let ports=VolunteerWorkerRelease.requiredFreePorts(allowRecordedVolunteer:allowRecordedVolunteer)
        for port in ports {
            do {
                let fd=try connect(port,deadline:Date().addingTimeInterval(4))
                Darwin.close(fd)
                throw WorkerError.invalid("PS5 port \(port) is already occupied. Stop the existing worker before contributing.")
            } catch LocalConnectError.refused(_) {continue}
        }
    }
    // Experimental FTP uses only the already selected private-subnet PS5.
    // It never accepts arbitrary paths or a server-supplied data connection host.
    func volunteerFTP(port:UInt16,settings:VolunteerWorkerConfig?,workerKey:String?=nil,allowRecordedVolunteer:Bool=false)async throws->VolunteerFTPResult {
        try await background{[self] in try synchronized{
            var stage="Checking selected PS5 and worker ports"
            do {
            guard !allowRecordedVolunteer || workerKey==nil else{throw VolunteerConfigError.invalid}
            try verifyConsole()
            try requireVolunteerPortsFree(allowRecordedVolunteer:allowRecordedVolunteer)
            stage="Connecting to FTP server"
            let ftp=try VolunteerConfigFTP(connect:{try self.connect($0,deadline:Date().addingTimeInterval(5))},port:port)
            stage="FTP login"
            try ftp.login()
            let path=VolunteerFTPPaths.config
            // First-time setup is explicit and requires a separately generated volunteer key.
            if let workerKey,let settings {
                guard VolunteerWorkerConfig.validWorkerKey(workerKey) else{throw VolunteerConfigError.invalid}
                stage="Checking configuration directory"
                try ftp.ensureGarlicDirectory()
                if try ftp.configurationMissing() {
                    let replacement=try settings.newConfiguration(workerKey:workerKey)
                    stage="Preparing configuration backup folder"
                    try ftp.ensureBackupDirectory()
                    let staged=VolunteerFTPPaths.staged(UUID())
                    stage="Uploading new configuration"
                    try ftp.upload(replacement,path:staged)
                    stage="Verifying staged configuration"
                    guard try ftp.download(staged)==replacement else{throw WorkerError.invalid("FTP staging verification failed. Configuration was not installed.")}
                    stage="Checking for conflicting workers or configuration"
                    try requireVolunteerPortsFree()
                    guard try ftp.configurationMissing() else{throw WorkerError.invalid("Configuration appeared during setup. Nothing was replaced.")}
                    stage="Installing new configuration"
                    try ftp.replace(staged,with:path)
                    stage="Reading installed configuration back"
                    guard try ftp.download(path)==replacement else{throw WorkerError.invalid("FTP read-back failed. Check the PS5 before starting the worker.")}
                    return VolunteerFTPResult(settings:settings,outcome:.created)
                }
            }
            stage="Downloading existing config.ini"
            let original=try ftp.download(path)
            stage="Validating existing configuration"
            guard let settings else{return VolunteerFTPResult(settings:try VolunteerWorkerConfig.existingSettings(original),outcome:.read)}
            if workerKey==nil,try VolunteerWorkerConfig.existingSettings(original)==settings {return VolunteerFTPResult(settings:settings,outcome:.unchanged)}
            stage="Preparing configuration changes"
            let replacement=try settings.mergedExisting(original,workerKey:workerKey)
            let suffix=UUID()
            stage="Preparing configuration backup folder"
            try ftp.ensureBackupDirectory()
            let backup=VolunteerFTPPaths.backup(suffix)
            let staged=VolunteerFTPPaths.staged(suffix)
            stage="Creating configuration backup"
            try ftp.upload(original,path:backup)
            stage="Verifying configuration backup"
            guard try ftp.download(backup)==original else{throw WorkerError.invalid("FTP backup verification failed. Original configuration was not replaced.")}
            stage="Uploading staged configuration"
            try ftp.upload(replacement,path:staged)
            stage="Verifying staged configuration"
            guard try ftp.download(staged)==replacement else{throw WorkerError.invalid("FTP staging verification failed. Original configuration was not replaced.")}
            stage="Rechecking worker ports and original configuration"
            try requireVolunteerPortsFree(allowRecordedVolunteer:allowRecordedVolunteer)
            guard try ftp.download(path)==original else{throw WorkerError.invalid("Configuration changed during FTP setup. Original configuration was not replaced.")}
            // Never delete the live config to accommodate a server that rejects replacement.
            stage="Replacing config.ini"
            try ftp.replace(staged,with:path)
            stage="Reading installed configuration back"
            guard try ftp.download(path)==replacement else{throw WorkerError.invalid("FTP read-back failed. Check the PS5 configuration and its backup before starting the worker.")}
            return VolunteerFTPResult(settings:settings,outcome:.updated)
            } catch is CancellationError {throw CancellationError()}
            catch {throw WorkerError.invalid("\(stage). \(error.localizedDescription)")}
        }}
    }
    struct PreparedVolunteerPayload:Sendable {
        let release:VolunteerWorkerRelease.Payload
        let bytes:Data
    }
    private final class VolunteerDownloadRedirects:NSObject,URLSessionTaskDelegate,@unchecked Sendable {
        let allowAssetRedirect:Bool
        init(allowAssetRedirect:Bool){self.allowAssetRedirect=allowAssetRedirect}
        func urlSession(_ session:URLSession,task:URLSessionTask,willPerformHTTPRedirection response:HTTPURLResponse,newRequest request:URLRequest,completionHandler:@escaping @Sendable (URLRequest?)->Void) {
            guard allowAssetRedirect,let url=request.url,url.scheme=="https",
                  url.user==nil,url.password==nil,url.port==nil,
                  ["release-assets.githubusercontent.com","objects.githubusercontent.com"].contains(url.host ?? "") else{
                completionHandler(nil);return
            }
            completionHandler(request)
        }
    }
    private static func volunteerDownload(_ url:URL,limit:Int,asset:Bool)async throws->Data {
        let config=URLSessionConfiguration.ephemeral
        config.timeoutIntervalForRequest=15;config.timeoutIntervalForResource=60
        config.urlCache=nil;config.httpCookieStorage=nil;config.urlCredentialStorage=nil
        config.httpShouldSetCookies=false
        let session=URLSession(configuration:config,delegate:VolunteerDownloadRedirects(allowAssetRedirect:asset),delegateQueue:nil)
        defer{session.invalidateAndCancel()}
        var request=URLRequest(url:url)
        if !asset {request.setValue("application/vnd.github+json",forHTTPHeaderField:"Accept")}
        let (stream,response)=try await session.bytes(for:request)
        guard let http=response as? HTTPURLResponse,http.statusCode==200,
              response.expectedContentLength<=Int64(limit) else{throw WorkerError.invalid("Official worker download failed.")}
        var data=Data()
        for try await byte in stream {
            guard data.count<limit else{throw WorkerError.invalid("Official worker integrity check failed. Nothing was sent to the PS5.")}
            data.append(byte)
        }
        return data
    }
    static func latestVolunteerRelease()async throws->VolunteerWorkerRelease.Payload {
        let url=URL(string:"https://api.github.com/repos/earthonion/garlic-worker/releases/latest")!
        let data=try await volunteerDownload(url,limit:256*1024,asset:false)
        guard let release=VolunteerWorkerRelease.latestPayload(data) else{throw WorkerError.invalid("Official worker integrity check failed. Nothing was sent to the PS5.")}
        return release
    }
    func prepareVolunteerPayload(report:@Sendable (String) async -> Void = {_ in})async throws->PreparedVolunteerPayload {
        let release=try await Self.latestVolunteerRelease()
        let data=try await Self.volunteerDownload(release.url,limit:release.size,asset:true)
        await report("Official worker downloaded. "+release.version)
        let digest=SHA256.hash(data:data).map{String(format:"%02x",$0)}.joined()
        guard release.matchesPayload(size:data.count,digest:digest,hasELFMagic:data.starts(with:[0x7f,0x45,0x4c,0x46])) else{
            throw WorkerError.invalid("Official worker integrity check failed. Nothing was sent to the PS5.")
        }
        await report("Payload size, SHA-256 and ELF header verified.")
        try await background{[self] in try synchronized{
            try verifyConsole()
            try requireVolunteerPortsFree()
        }}
        await report("PS5 preflight checks passed.")
        return PreparedVolunteerPayload(release:release,bytes:data)
    }
    func deliverVolunteerPayload(_ prepared:PreparedVolunteerPayload)async throws {
        try await background{[self] in try synchronized{
            try verifyConsole()
            try requireVolunteerPortsFree()
            let bytes=prepared.bytes
            let digest=SHA256.hash(data:bytes).map{String(format:"%02x",$0)}.joined()
            guard prepared.release.matchesPayload(size:bytes.count,digest:digest,hasELFMagic:bytes.starts(with:[0x7f,0x45,0x4c,0x46])) else{throw WorkerError.invalid("Official worker integrity check failed.")}
            let fd=try connect(VolunteerWorkerRelease.loaderPort,deadline:Date().addingTimeInterval(5))
            defer{Darwin.close(fd)}
            try NativePairing.send(fd,data:bytes,deadline:Date().addingTimeInterval(30))
            guard Darwin.shutdown(fd,SHUT_WR)==0 else{throw NativePairing.error("Finish volunteer worker delivery")}
        }}
    }
    func volunteerKillPortReachable()async throws->Bool {
        try await background{[self] in try synchronized{
            try verifyConsole()
            do {
                let fd=try connect(VolunteerWorkerRelease.killPort,deadline:Date().addingTimeInterval(5))
                Darwin.close(fd);return true
            } catch LocalConnectError.refused(_) {return false}
        }}
    }
    func emergencyStopVolunteer()async throws {
        try await background{[self] in try synchronized{
            try verifyConsole()
            let fd=try connect(VolunteerWorkerRelease.killPort,deadline:Date().addingTimeInterval(5))
            defer{Darwin.close(fd)}
            // Official upstream raw kill command; no identity, graceful drain,
            // or acknowledgement. Only called with explicit emergency consent.
            try NativePairing.send(fd,data:Data("kill".utf8),deadline:Date().addingTimeInterval(5))
            guard Darwin.shutdown(fd,SHUT_WR)==0 else{throw NativePairing.error("Finish emergency stop request")}
        }}
    }
    private func openWorker(deadline:Date)throws->(Int32,[String:Any]) {
        func open()throws->(Int32,[String:Any]){
            let end=min(deadline,Date().addingTimeInterval(5))
            let fd=try connect(9023,deadline:end)
            do{
                let hello=try greeting(fd,deadline:end)
                if let firmware=Self.reportedFirmware(hello),!JBFirmware.eligible(firmware,limit:configuration.limit){throw WorkerError.invalid("Worker-reported PS5 firmware exceeds the configured limit.")}
                return (fd,hello)
            }
            catch{Darwin.close(fd);throw error}
        }
        do{
            do{return try open()}
            catch LocalConnectError.transient(_,_) {
                // Retry only a fresh connection, before sending any payload.
                try BlockingIO.checkCancellation()
                Thread.sleep(forTimeInterval:0.5)
                return try open()
            }
        }
        catch LocalConnectError.refused(_) {
            try deploy()
            let until=min(deadline,Date().addingTimeInterval(45))
            while Date()<until {
                try BlockingIO.checkCancellation()
                do {
                    let pair=try open();ownedInstance=instance(pair.1);return pair
                }catch LocalConnectError.refused(_) {Thread.sleep(forTimeInterval:0.5)}
            }
            throw WorkerError.invalid("Helper was sent, but no compatible worker answered. Check the PS5 payload log.")
        }
    }
    private func synchronized<T>(_ work:()throws->T)throws->T {
        lock.lock();defer{lock.unlock()}
        try BlockingIO.checkCancellation()
        return try work()
    }
    func prepare()async throws {
        try await background{[self] in try synchronized{
            try verifyConsole()
            let (fd,_)=try openWorker(deadline:Date().addingTimeInterval(60));Darwin.close(fd)
        }}
    }
    func derive(client:Data,server:Data,deadline:Date)async throws->WorkerClient.DerivedKeys {
        try await background{[self] in try synchronized{
            guard client.count==16,server.count==16,Date()<deadline else{throw WorkerError.invalid("Invalid local Oracle handshake.")}
            try verifyConsole()
            var stage="worker greeting (9023)"
            do {
                let (worker,_)=try openWorker(deadline:deadline);Darwin.close(worker)
                stage="Oracle connection (9022)"
                let fd=try connect(9022,deadline:min(deadline,Date().addingTimeInterval(5)))
                defer{Darwin.close(fd)}
                stage="Oracle request"
                try NativePairing.send(fd,data:client+server,deadline:deadline)
                stage="Oracle response"
                let bytes=try NativePairing.read(fd,count:40,deadline:deadline)
                return WorkerClient.DerivedKeys(receiveKey:Data(bytes[0..<16]),sendKey:Data(bytes[16..<32]),receiveNonce:Data(bytes[32..<36]),sendNonce:Data(bytes[36..<40]))
            } catch is CancellationError {throw CancellationError()}
            catch {throw WorkerError.invalid("Local transfer key derivation failed at "+stage+": "+error.localizedDescription)}
        }}
    }
    func process(operation:GarlicCore.Operation,account:String,file:URL,targetTitle:String?,destination:URL,reuseOriginal:URL?=nil,report:@escaping @Sendable (String)->Void = {_ in})async throws->Int {
        try await background{[self] in try synchronized{
            var originalInput:LocalWorkerArchive.OriginalReuseInput?
            if let reuseOriginal {
                guard configuration.experimental,operation == .encrypt,targetTitle==nil else{throw WorkerError.invalid("Original CoW reuse requires the experimental local helper and ordinary encryption.")}
                originalInput=try LocalWorkerArchive.originalReuseInput(file:file,original:reuseOriginal)
            }
            let input=destination.deletingLastPathComponent().appendingPathComponent(UUID().uuidString+".zip")
            defer{try? FileManager.default.removeItem(at:input)}
            if let originalInput {
                try DiskSaveIO.writeNewFile(input){try $0.write(contentsOf:originalInput.archive)}
            } else {
                try LocalWorkerArchive.writeInput(file:file,operation:operation,to:input)
            }
            let inputSize=try input.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
            var params=try LocalWorkerArchive.parameters(operation:operation,account:account,targetTitle:targetTitle)
            if originalInput != nil {params["reuse_original_cow"]=true}
            try verifyConsole()
            let deadline=Date().addingTimeInterval(3600)
            let (fd,hello)=try openWorker(deadline:deadline)
            defer{Darwin.close(fd)}
            if originalInput != nil {
                let capabilities=Set(hello["capabilities"] as? [String] ?? [])
                guard capabilities.contains("original_cow_reuse"),capabilities.contains("original_cow_resize") else {
                    throw WorkerError.invalid("Running local helper lacks variable-size CoW reuse. Stop the old helper and start the new experimental helper.")
                }
            }
            if targetTitle != nil,!(hello["capabilities"] as? [String] ?? []).contains("target_title_id"){throw WorkerError.invalid("The local helper does not support target title IDs.")}
            let id=UUID().uuidString.lowercased()
            try send(fd,["type":"job","id":id,"operation":operation.rawValue,"platform":"ps5","params":params],deadline:deadline)
            var sent=false,result:Int?
            while true {
                try BlockingIO.checkCancellation()
                let value=try message(fd,deadline:deadline)
                guard value["job_id"] as? String==id else{throw WorkerError.invalid("Local worker job ID mismatch.")}
                switch value["type"] as? String {
                case "log":
                    guard let message=value["msg"] as? String else{throw WorkerError.invalid("Invalid worker log.")}
                    let level=(value["level"] as? String ?? "INFO").uppercased()
                    let safeLevel=["INFO","WARNING","ERROR","DEBUG"].contains(level) ? level : "INFO"
                    report("[\(safeLevel)] "+String(message.prefix(1000)))
                case "file_request":
                    guard !sent,result==nil else{throw WorkerError.invalid("Duplicate local input request.")}
                    sent=true
                    try send(fd,["type":"file_data","job_id":id,"size":inputSize],deadline:deadline)
                    let reader=try FileHandle(forReadingFrom:input)
                    defer{try? reader.close()}
                    var remaining=inputSize
                    while remaining>0 {
                        let n=min(65536,remaining)
                        guard let chunk=try reader.read(upToCount:n),chunk.count==n else{throw WorkerError.invalid("Staged worker input changed.")}
                        try NativePairing.send(fd,data:chunk,deadline:deadline)
                        remaining-=n
                    }
                case "result_start":
                    guard sent,result==nil,let count=value["size"] as? Int,(5...128*1024*1024).contains(count) else{throw WorkerError.invalid("Invalid or oversized local result.")}
                    try DiskSaveIO.writeNewFile(destination){out in
                        var remaining=count
                        while remaining>0 {
                            let chunk=try NativePairing.read(fd,count:min(65536,remaining),deadline:deadline)
                            if remaining==count,!chunk.starts(with:[80,75,3,4]) {throw WorkerError.invalid("Local result is not a ZIP.")}
                            try out.write(contentsOf:chunk)
                            remaining-=chunk.count
                        }
                    }
                    if let originalInput {try originalInput.validateResult(Data(contentsOf:destination,options:.alwaysMapped))}
                    result=count
                    try send(fd,["type":"result_ok","job_id":id],deadline:deadline)
                case "status":
                    switch value["status"] as? String {
                    case "running":continue
                    case "failed":throw WorkerError.invalid("Local save processing failed: "+String((value["error"] as? String ?? "Unknown worker error").prefix(250)))
                    case "done":guard let result else{throw WorkerError.invalid("Local helper completed without a result.")};return result
                    default:throw WorkerError.invalid("Unexpected local job status.")
                    }
                default:throw WorkerError.invalid("Unexpected local worker message.")
                }
            }
        }}
    }
    func stop(explicit:Bool)async throws {
        try await background{[self] in
            try synchronized {
                if !explicit && ownedInstance==nil{return}
                try verifyConsole()
                let end=Date().addingTimeInterval(5)
                let fd=try connect(9023,deadline:end)
                let hello:[String:Any]
                do{hello=try greeting(fd,deadline:end);Darwin.close(fd)}
                catch{Darwin.close(fd);throw error}
                guard let id=instance(hello),explicit || id==ownedInstance else{throw WorkerError.invalid("The running helper is not the app-started instance.")}
                let control=try connect(9024,deadline:Date().addingTimeInterval(5))
                defer{Darwin.close(control)}
                let until=Date().addingTimeInterval(5)
                let reply=try message(control,deadline:until,max:8192)
                guard reply["type"] as? String=="hello",reply["protocol"] as? String=="garlic-local-control-v1",reply["instance_id"] as? String==id else{throw WorkerError.invalid("Local helper shutdown identity mismatch.")}
                try send(control,["type":"shutdown","instance_id":id],deadline:until)
                let ack=try message(control,deadline:until)
                guard ack["type"] as? String=="shutdown_accepted",ack["instance_id"] as? String==id else{throw WorkerError.invalid("Helper did not confirm shutdown.")}
                ownedInstance=nil
            }
        }
    }
}

private final class VolunteerConfigFTP {
    private var fd:Int32
    private let connect:(UInt16)throws->Int32
    private let port:UInt16
    init(connect:@escaping (UInt16)throws->Int32,port:UInt16)throws {
        self.connect=connect;self.port=port
        fd=try connect(port)
    }
    private func reconnect()throws {
        if fd>=0 {Darwin.close(fd);fd = -1}
        fd=try connect(port)
        try login()
    }
    func login()throws {
        try expect(reply().0,[220])
        let user=try command("USER anonymous").0
        if user==331 {try expect(command("PASS anonymous").0,[230])}
        else {try expect(user,[230])}
        try expect(command("TYPE I").0,[200])
    }
    deinit {if fd>=0 {Darwin.close(fd)}}
    private func expect(_ code:Int,_ allowed:[Int])throws {
        guard allowed.contains(code) else{throw WorkerError.invalid("FTP request rejected (code \(code)).")}
    }
    private func line(_ deadline:Date)throws->String {
        var data=Data()
        while data.count<4096 {
            let byte=try NativePairing.read(fd,count:1,deadline:deadline)
            if byte.first==10 {return String(decoding:data,as:UTF8.self).trimmingCharacters(in:CharacterSet(charactersIn:"\r"))}
            data.append(byte)
        }
        throw WorkerError.invalid("FTP response exceeds the supported limit.")
    }
    private func reply()throws->(Int,String) {
        let deadline=Date().addingTimeInterval(10)
        let first=try line(deadline)
        guard first.count>=4,let code=Int(first.prefix(3)),(100...599).contains(code) else{throw WorkerError.invalid("Invalid FTP response.")}
        if first.dropFirst(3).first=="-" {
            for _ in 0..<64 {
                let next=try line(deadline)
                if next.hasPrefix(String(code)+" ") {return (code,next)}
            }
            throw WorkerError.invalid("FTP response exceeds the supported limit.")
        }
        guard first.dropFirst(3).first==" " else{throw WorkerError.invalid("Invalid FTP response.")}
        return (code,first)
    }
    private func command(_ command:String)throws->(Int,String) {
        try NativePairing.send(fd,data:Data((command+"\r\n").utf8),deadline:Date().addingTimeInterval(5))
        return try reply()
    }
    private func dataSocket()throws->Int32 {
        let response=try command("PASV")
        try expect(response.0,[227])
        guard let start=response.1.firstIndex(of:"("),let end=response.1[start...].firstIndex(of:")") else{throw WorkerError.invalid("Invalid FTP passive port.")}
        let parts=response.1[response.1.index(after:start)..<end].split(separator:",",omittingEmptySubsequences:false)
        let numbers=parts.compactMap{Int($0.trimmingCharacters(in:.whitespaces))}
        guard parts.count==6,numbers.count==6,numbers.allSatisfy({(0...255).contains($0)}) else{throw WorkerError.invalid("Invalid FTP passive port.")}
        let port=numbers[4]*256+numbers[5]
        guard port>=1024,![9021,9022,9023,9024,8088].contains(port) else{throw WorkerError.invalid("Unsafe FTP passive port.")}
        // Always reconnect to the selected PS5, not the address advertised by PASV.
        return try connect(UInt16(port))
    }
    // Directory listings must succeed before treating a path as missing.
    // A generic 550 from RETR alone could mean a permission error.
    private func names(_ directory:String)throws->Set<String> {
        let bytes=try receiveData("NLST "+directory,limit:65536)
        guard let text=String(data:bytes,encoding:.utf8),!text.contains("\0") else{throw WorkerError.invalid("FTP directory listing could not be verified.")}
        return Set(text.components(separatedBy:.newlines).filter{!$0.isEmpty}.map{
            ($0 as NSString).lastPathComponent
        })
    }
    private func ensureDirectory(_ directory:String)throws {
        // Some PS5 FTP servers reject NLST with 502 even though RETR works.
        // CWD verifies the known directory without a listing. MKD never
        // replaces an existing file. A 550 alone is not proof of absence.
        try reconnect()
        let probe=try command("CWD "+directory).0
        switch VolunteerFTPDirectoryReply.probe(probe) {
        case .exists:return
        case .reject:
            throw WorkerError.invalid("FTP CWD rejected (code \(probe)).")
        case .tryCreate:
            try reconnect()
            let created=try command("MKD "+directory).0
            // Even when MKD fails (e.g. another client created the directory),
            // only a successful fresh CWD can establish directory readiness.
            try reconnect()
            let verified=try command("CWD "+directory).0
            guard VolunteerFTPDirectoryReply.probe(verified) == .exists else {
                throw WorkerError.invalid("FTP MKD returned \(created); directory CWD verification failed (code \(verified)).")
            }
        }
    }
    func ensureGarlicDirectory()throws {
        try ensureDirectory(VolunteerFTPPaths.directory)
    }
    func ensureBackupDirectory()throws {
        try ensureDirectory(VolunteerFTPPaths.backups)
    }
    func configurationMissing()throws->Bool {
        try !names("/data/garlic").contains("config.ini")
    }
    func download(_ path:String)throws->Data {
        try receiveData("RETR "+path,limit:4095)
    }
    private func receiveData(_ request:String,limit:Int)throws->Data {
        // Avoid delayed completion replies leaking into the next operation.
        try reconnect()
        let dataFD=try dataSocket()
        defer{Darwin.close(dataFD)}
        try expect(command(request).0,[125,150])
        let deadline=Date().addingTimeInterval(10)
        var result=Data(),buffer=[UInt8](repeating:0,count:4096)
        while true {
            try Task.checkCancellation()
            guard Date()<deadline else{throw WorkerError.invalid("FTP download timed out.")}
            var p=pollfd(fd:dataFD,events:Int16(POLLIN),revents:0)
            let ready=Darwin.poll(&p,1,100)
            if ready<0 {if errno==EINTR{continue};throw NativePairing.error("FTP read")}
            if ready==0 {continue}
            let n=buffer.withUnsafeMutableBytes{Darwin.recv(dataFD,$0.baseAddress!,4096,0)}
            if n==0 {break}
            if n<0 {if errno==EAGAIN || errno==EWOULDBLOCK || errno==EINTR{continue};throw NativePairing.error("FTP read")}
            result.append(contentsOf:buffer.prefix(n))
            guard result.count<=limit else{throw WorkerError.invalid("FTP response exceeds the supported limit.")}
        }
        try expect(reply().0,[226,250])
        return result
    }
    func upload(_ bytes:Data,path:String)throws {
        try reconnect()
        let dataFD=try dataSocket()
        do {
            try expect(command("STOR "+path).0,[125,150])
            try NativePairing.send(dataFD,data:bytes,deadline:Date().addingTimeInterval(10))
            guard Darwin.shutdown(dataFD,SHUT_WR)==0 else{throw NativePairing.error("FTP upload")}
        } catch {
            Darwin.close(dataFD)
            throw error
        }
        Darwin.close(dataFD)
        try expect(reply().0,[226,250])
    }
    func replace(_ staged:String,with path:String)throws {
        // Isolate rename from any delayed completion reply on the data-transfer
        // session. A nonstandard 226 is only tolerated for RNTO, never RNFR.
        try reconnect()
        let from=try command("RNFR "+staged).0
        guard VolunteerFTPRenameReply.acceptsSource(from) else{throw WorkerError.invalid("FTP rename source rejected (code \(from)).")}
        let to=try command("RNTO "+path).0
        guard VolunteerFTPRenameReply.acceptsDestination(to) else{throw WorkerError.invalid("FTP rename destination rejected (code \(to)).")}
        // Callers MUST verify the installed bytes. Use a fresh control session
        // for that read, so a duplicate completion cannot be mistaken for it.
        try reconnect()
    }
}
