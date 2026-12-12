import SwiftUI
import Darwin
import UIKit
import GarlicCore

private struct PortProbe: Identifiable, Sendable {
    let port: UInt16
    let udp: Bool
    let ipv6: Bool
    var id: String { "\(udp ? "UDP" : "TCP") \(port) · IPv\(ipv6 ? 6 : 4)" }
    static let checks: [PortProbe] = [
        .init(port:1004,udp:false,ipv6:false),
        .init(port:1005,udp:false,ipv6:false),
        .init(port:1006,udp:true,ipv6:false),
        .init(port:1005,udp:false,ipv6:true),
        .init(port:1004,udp:false,ipv6:true),
        .init(port:1006,udp:true,ipv6:true),
        .init(port:11004,udp:false,ipv6:false),
        .init(port:11005,udp:false,ipv6:false),
        .init(port:11006,udp:true,ipv6:false)
    ]
    func run() -> PortResult {
        let fd = Darwin.socket(ipv6 ? AF_INET6 : AF_INET, udp ? SOCK_DGRAM : SOCK_STREAM, udp ? IPPROTO_UDP : IPPROTO_TCP)
        guard fd >= 0 else { return failure("socket",errno) }
        defer { Darwin.close(fd) }
        // IPv6-only avoids conflating dual-stack and separate IPv4 binding.
        if ipv6 {
            var only: Int32 = 1
            let result = setsockopt(fd,IPPROTO_IPV6,IPV6_V6ONLY,&only,socklen_t(MemoryLayout<Int32>.size))
            guard result == 0 else { return failure("IPV6_V6ONLY",errno) }
        }
        let result: Int32
        if ipv6 {
            var addr = sockaddr_in6()
            addr.sin6_len = UInt8(MemoryLayout<sockaddr_in6>.size)
            addr.sin6_family = sa_family_t(AF_INET6)
            addr.sin6_port = port.bigEndian
            result = withUnsafePointer(to:&addr) { pointer in
                pointer.withMemoryRebound(to:sockaddr.self,capacity:1) {
                    Darwin.bind(fd,$0,socklen_t(MemoryLayout<sockaddr_in6>.size))
                }
            }
        } else {
            var addr = sockaddr_in()
            addr.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
            addr.sin_family = sa_family_t(AF_INET)
            addr.sin_port = port.bigEndian
            result = withUnsafePointer(to:&addr) { pointer in
                pointer.withMemoryRebound(to:sockaddr.self,capacity:1) {
                    Darwin.bind(fd,$0,socklen_t(MemoryLayout<sockaddr_in>.size))
                }
            }
        }
        guard result == 0 else { return failure("bind",errno) }
        if !udp {
            guard Darwin.listen(fd,1) == 0 else { return failure("listen",errno) }
        }
        return PortResult(probe:self,passed:true,detail:udp ? "Bind succeeded" : "Bind and listen succeeded")
    }
    private func failure(_ stage:String,_ code:Int32) -> PortResult {
        PortResult(probe:self,passed:false,detail:"\(stage): \(String(cString:strerror(code))) (errno \(code))")
    }
}
private struct PortResult: Identifiable, Sendable {
    let probe: PortProbe
    let passed: Bool
    let detail: String
    var id:String { probe.id }
}

struct DiagnosticCheck:Identifiable,Sendable {
    let title:String
    let state:String
    let detail:String
    var id:String {title}
}
struct DiagnosticCheckRow:View {
    let check:DiagnosticCheck
    var body:some View {
        VStack(alignment:.leading,spacing:4){
            HStack {
                Label(check.title,systemImage:check.state=="Pass" ? "checkmark.circle.fill" : (check.state=="Fail" ? "xmark.circle.fill" : "info.circle"))
                    .foregroundStyle(check.state=="Pass" ? Color.green : (check.state=="Fail" ? Color.red : (check.state=="Warning" ? Color.orange : Color.secondary)))
                Spacer()
                Text(check.state).garlicFont(.caption,weight:.medium)
            }
            Text(AppLocalization.displayCopy(check.detail)).garlicFont(.caption).foregroundStyle(.secondary)
        }
    }
}
@MainActor struct NetworkDiagnosticsView: View {
    @AppStorage("privacyMode") private var privacyMode=false
    @State private var running = false
    @State private var results: [PortResult] = []
    @State private var copied = false
    @ObservedObject var model:Model
    @Environment(\.garlicScreenPalette) private var palette
    @State private var extra:[DiagnosticCheck]=[]
    @State private var checkedAt:Date?
    @State private var includeLogs=false
    @State private var consoleIP=""
    @Environment(\.openURL) private var openURL
    private var report: String {
        var lines=["GarlicTransfer iOS diagnostics", "Build: "+AppBuild.display,"iOS "+UIDevice.current.systemVersion,
                   "Checked: "+(checkedAt?.formatted(date:.abbreviated,time:.standard) ?? "Not run"),
                   "Local bind checks do not prove inbound reachability.",
                   "Save processing: "+(model.useLocalWorker ? "Local JB Worker" : "GarlicSaves"),
                   "Transfer Oracle: "+(model.useLocalTransferOracle ? "Local JB Worker" : "GarlicSaves")]
        lines += extra.map{"\($0.title): \($0.state) — \($0.detail)"}
        lines += results.map{"\($0.id): \($0.passed ? "PASS" : "FAIL") — \($0.detail)"}
        if includeLogs && !privacyMode {lines += ["Recent activity (review before sharing)",model.reportText]}
        return lines.joined(separator:"\n")
    }
    var body: some View {
        List {
            Group {
            Section("Tester tools") {
                NavigationLink {TesterDiagnosticsView(model:model)} label:{Label("App tests & bug report",systemImage:"stethoscope")}
            }
            Section("Overview") {
                LabeledContent("App build",value:AppBuild.display)
                LabeledContent("iOS",value:UIDevice.current.systemVersion)
                LabeledContent("Backend",value:model.useLocalWorker ? "Local JB Worker" : "GarlicSaves")
                LabeledContent("Transfer Oracle",value:model.useLocalTransferOracle ? "Local JB Worker" : "GarlicSaves")
                LabeledContent("Work state",value:model.busy ? "Busy" : "Idle")
                LabeledContent("Queued items",value:String(model.items.filter{$0.phase != "done"}.count))
                LabeledContent("Remote authorization",value:model.credentials == nil ? "Not configured" : "Configured (not tested)")
                if let checkedAt {LabeledContent("Last checked",value:checkedAt.formatted(date:.omitted,time:.standard))}
            }
            Section("Compatibility test") {
                Text("Checks whether this signed app can open the ports used by the PS5 transfer protocol. Each socket closes immediately after its test. No pairing, network messages, or save transfers are performed.").garlicFont(.subheadline)
                Button {
                    runAll()
                } label: {
                    HStack {
                        Label(running ? "Testing…" : "Run all diagnostics",systemImage:"network")
                        if running { Spacer(); ProgressView() }
                    }
                }.disabled(running || model.busy || model.searching || model.pairing)
                if !results.isEmpty || !extra.isEmpty {
                    Toggle("Include recent activity log",isOn:$includeLogs).disabled(privacyMode)
                    Text("Review reports before sharing. Logs are optional. No account keys or save files are included by the diagnostic checks.").garlicFont(.caption).foregroundStyle(.secondary)
                    Button {
                        UIPasteboard.general.string = report
                        copied = true
                    } label: { Label(copied ? "Copied" : "Copy diagnostic results",systemImage:"doc.on.doc") }
                    ShareLink(item:report) { Label("Share diagnostic results",systemImage:"square.and.arrow.up") }
                }
            }
            Section("Required PS5 ports") {
                ForEach(PortProbe.checks.filter { $0.port < 1024 }) { probe in
                    resultRow(probe)
                }
            }
            Section("Alternative ports") {
                ForEach(PortProbe.checks.filter { $0.port >= 1024 }) { probe in
                    resultRow(probe)
                }
                Text("Passing alternative ports does not establish that the PS5 accepts them.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            Section("Connection and device checks") {
                PrivacyTextField("Regular PS5 IPv4 address (optional)",text:$consoleIP).keyboardType(.numbersAndPunctuation).textInputAutocapitalization(.never).autocorrectionDisabled().disabled(running)
                ForEach(extra){check in DiagnosticCheckRow(check:check)}
                if extra.isEmpty {Text("Run all diagnostics to check private Wi-Fi, PS5 discovery, storage and app configuration.").garlicFont(.caption).foregroundStyle(.secondary)}
            }
            Section("Local JB Worker") {
                NavigationLink {LocalJBWorkerSettingsView(model:model)} label:{Label("Configure JB worker",systemImage:"gamecontroller")}
                    .disabled(model.busy || running)
                Text("The JB-specific listener, Oracle, worker and helper diagnostics are in Configure JB worker.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            Section("Local network access") {
                Button("Open iOS app settings") {
                    if let url = URL(string:UIApplication.openSettingsURLString) { openURL(url) }
                }
                Text("Allow Local Network access and confirm that Locate PS5 works. A successful bind does not prove inbound traffic is permitted or that pairing works.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            }.listRowBackground(palette.card)
        }.garlicListBackground(palette.background).navigationTitle("Diagnostics").navigationBarTitleDisplayMode(.inline)
        .onAppear{if consoleIP.isEmpty{consoleIP=model.selectedConsole?.ip ?? model.consoleIP}}
    }
    private func runAll(){
        let ip=consoleIP.trimmingCharacters(in:.whitespacesAndNewlines)
        let backend=model.useLocalWorker
        let transferBackend=model.useLocalTransferOracle
        let configured=model.localConfig != nil
        let authorized=model.credentials != nil
        let started=Date()
        TesterDiagnosticsStore.shared.add("Network checks started")
        running=true;results=[];extra=[];copied=false
        Task {
            defer{running=false;checkedAt=Date()}
            let result=await Task.detached(priority:.userInitiated){ () -> ([PortResult],[DiagnosticCheck]) in
                var rows:[DiagnosticCheck]=[]
                let ports=PortProbe.checks.map{probe in
                    let start=Date();let result=probe.run()
                    TesterDiagnosticsStore.emit("\(probe.id): \(result.passed ? "PASS" : "FAIL") — \(result.detail) (\(Int(Date().timeIntervalSince(start)*1000)) ms)")
                    return result
                }
                do {
                    let (local,mask)=try LANDiscovery.wifi()
                    rows.append(.init(title:"Private IPv4 Wi-Fi",state:"Pass",detail:"Wi-Fi interface and private IPv4 available."))
                    if let peer=IPv4DiscoveryScope.parse(ip),IPv4DiscoveryScope.allowed(peer,local:local,mask:mask){
                        do {
                            let found=try LANDiscovery.scan(manualIP:ip,cachedIP:nil,responseWindow:6)
                            rows.append(.init(title:"PS5 discovery / Local Network",state:found.isEmpty ? "Warning" : "Pass",detail:found.isEmpty ? "No Sony UDP response. Check Local Network permission, console state and router isolation." : "Sony discovery reply received; local traffic works."))
                        }catch{rows.append(.init(title:"PS5 discovery / Local Network",state:"Fail",detail:"Discovery request failed. Check Local Network permission and console address."))}
                    }else{rows.append(.init(title:"PS5 discovery / Local Network",state:"Not tested",detail:"Enter an address on the same private subnet. iOS permission cannot be read directly."))}
                }catch{rows.append(.init(title:"Private IPv4 Wi-Fi",state:"Fail",detail:"No supported private IPv4 Wi-Fi interface."))
                rows.append(.init(title:"PS5 discovery / Local Network",state:"Not tested",detail:"Wi-Fi prerequisite failed."))}
                do {
                    let values=try FileManager.default.temporaryDirectory.resourceValues(forKeys:[.volumeAvailableCapacityKey])
                    if let capacity=values.volumeAvailableCapacity {
                        rows.append(.init(title:"Available storage",state:capacity<512*1024*1024 ? "Warning" : "Pass",detail:ByteCountFormatter.string(fromByteCount:Int64(capacity),countStyle:.file)+" free; actual save requirements vary."))
                    }else{rows.append(.init(title:"Available storage",state:"Not tested",detail:"Capacity unavailable."))}
                }catch{rows.append(.init(title:"Available storage",state:"Not tested",detail:"Capacity unavailable."))}
                rows.append(.init(title:"Selected backend configuration",state:(backend ? configured : authorized) ? "Pass" : "Warning",detail:backend ? (configured ? "Local configuration saved; use JB diagnostics to verify." : "No eligible local configuration.") : (authorized ? "Remote credentials present; server authentication not tested." : "Remote credentials not configured.")))
                rows.append(.init(title:"Transfer Oracle configuration",state:TransferOraclePolicy.ready(local:transferBackend,localConfigured:configured,remoteAuthorized:authorized) ? "Pass" : "Warning",detail:transferBackend ? "Local transfer Oracle selected; live key derivation not tested." : "GarlicSaves transfer Oracle selected; server authentication not tested."))
                return (ports,rows)
            }.value
            results=result.0;extra=result.1
            let rows=extra + results.map{DiagnosticCheck(title:$0.id,state:$0.passed ? "Pass" : "Fail",detail:$0.detail)}
            TesterDiagnosticsStore.shared.capture("Network",rows:rows,started:started)
        }
    }
    private func resultRow(_ probe:PortProbe) -> some View {
        let result = results.first { $0.id == probe.id }
        return HStack(alignment:.top) {
            VStack(alignment:.leading,spacing:4) {
                Text(probe.id)
                if let result { Text((privacyMode ? "Hidden in Privacy mode" : AppLocalization.displayCopy(result.detail))).garlicFont(.caption).foregroundStyle(.secondary) }
            }
            Spacer()
            if let result {
                Label(result.passed ? "Pass" : "Fail",systemImage:result.passed ? "checkmark.circle.fill" : "xmark.circle.fill").garlicFont(.caption).foregroundStyle(result.passed ? Color.green : Color.orange)
            } else {
                Text(running ? "Testing" : "Not tested").garlicFont(.caption).foregroundStyle(.secondary)
            }
        }
    }
}
