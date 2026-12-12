import SwiftUI
import UIKit
import UniformTypeIdentifiers
import GarlicCore

@MainActor final class TesterDiagnosticsStore:ObservableObject {
    static let shared=TesterDiagnosticsStore()
    @Published private(set) var lines:[String]=[]
    @Published private(set) var groups:[String:[DiagnosticCheck]]=[:]
    @Published private(set) var timestamps:[String:Date]=[:]
    @Published private(set) var durations:[String:Int]=[:]
    func add(_ value:String,date:Date=Date()){
        lines.append(date.formatted(date:.abbreviated,time:.standard)+" "+PrivacyText.redact(value))
        if lines.count>300 {lines.removeFirst(lines.count-300)}
    }
    nonisolated static func emit(_ value:String){
        let date=Date()
        Task{@MainActor in shared.add(value,date:date)}
    }
    func capture(_ name:String,rows:[DiagnosticCheck],started:Date){
        groups[name]=rows.map{.init(title:$0.title,state:$0.state,detail:PrivacyText.redact($0.detail))}
        timestamps[name]=Date();durations[name]=Int(Date().timeIntervalSince(started)*1000)
        for row in rows {add("\(name) / \(row.title): \(row.state) — \(row.detail)")}
        add("\(name) completed in \(durations[name] ?? 0) ms")
    }
    func clear(){lines=[]}
    static func jbAdvice(checks:[LocalJBPortResult],rows:[DiagnosticCheck])->String {
        if rows.contains(where:{$0.state=="Fail" && ($0.title=="Private IPv4 Wi-Fi" || $0.title=="PS5 address / subnet")}) {return "Fix Wi-Fi or the console IP first; worker tests cannot run."}
        if rows.contains(where:{$0.title=="Reported firmware" && $0.state=="Fail"}) {return "Reported firmware is not eligible. Verify firmware and the configured limit."}
        if checks.contains(where:{$0.service=="Local worker" && $0.passed}) {
            return checks.contains(where:{$0.service=="Local Oracle" && $0.passed}) ? "Worker protocol and Oracle TCP are reachable. A disposable save test can verify processing." : "Worker responds but Oracle TCP is not verified. Review the PS5 helper log."
        }
        if checks.contains(where:{$0.service=="Payload listener" && $0.passed}) {return "Payload listener reachable — local worker not verified. The server Garlic Worker does not expose the required local protocol. Confirm the selected console, enable automatic deployment, press Start local helper, then rerun diagnostics. Port checks alone do not send the helper."}
        return "No compatible worker or listener verified. Check the PS5 IP, Local Network permission and payload listener state."
    }
}

private struct TesterReportDocument:FileDocument {
    static var readableContentTypes:[UTType]{[.plainText]}
    var text:String
    init(text:String){self.text=text}
    init(configuration:ReadConfiguration)throws {
        text=String(decoding:configuration.file.regularFileContents ?? Data(),as:UTF8.self)
    }
    func fileWrapper(configuration:WriteConfiguration)throws->FileWrapper {
        FileWrapper(regularFileWithContents:Data(text.utf8))
    }
}

@MainActor struct TesterDiagnosticsView:View {
    @ObservedObject var model:Model
    var localJB=false
    @ObservedObject private var store=TesterDiagnosticsStore.shared
    @ObservedObject private var updates=UpdateMonitor.shared
    @Environment(\.garlicScreenPalette) private var palette
    @AppStorage("privacyMode") private var privacyMode=false
    @AppStorage("localJBLoaderPort") private var loaderPort=9021
    @AppStorage("localJBWorkerFirmware") private var firmware=""
    @State private var install="Unknown"
    @State private var description=""
    @State private var logs=false
    @State private var running=false
    @State private var export=false
    @State private var document=TesterReportDocument(text:"")
    @State private var exportMessage=""
    @State private var pairConfirm=false
    @State private var saveConfirm=false
    @State private var picker=false
    @State private var pairingStarted:Date?
    @State private var checkTask:Task<Void,Never>?
    private var blocked:Bool {running || model.busy || model.searching || model.pairing}
    private var reportGroups:[String] {
        ["Network","Feature tests","Live pairing"]
    }
    private var report:String {
        var lines=[
            "## GarlicTransfer iOS Bug Report",
            "### Device Information",
            "- Device: "+FeedbackReport.hardwareModel,
            "- OS Version: "+UIDevice.current.systemVersion,
            "- App Version / Build: "+AppBuild.display,
            "- Installation method: "+install
        ]
        lines += ["### App Configuration",
                  "- Save processing: "+(model.useLocalWorker ? "Local JB Worker" : "GarlicSaves"),
                  "- Transfer Oracle: "+(model.useLocalTransferOracle ? "Local JB Worker" : "GarlicSaves"),
                  "- Network proxy enabled: "+(model.proxyAddress.isEmpty ? "No" : "Yes"),
                  "- Remote authorization configured: "+(model.credentials == nil ? "No" : "Yes"),
                  "- Queued entries: \(model.items.count)"]
        lines += ["### Issue Description",description.isEmpty || privacyMode ? "(Add a description before submitting.)" : description]
        lines += ["### Diagnostic Results","Results are from the current app session. Rerun checks after changing consoles or settings."]
        for name in reportGroups {
            guard let rows=store.groups[name] else {
                lines.append("- \(name): Not tested")
                continue
            }
            lines.append("\n**\(name)** — "+(store.timestamps[name]?.formatted(date:.abbreviated,time:.standard) ?? "")+" (\(store.durations[name] ?? 0) ms)")
            lines += rows.map{"- \($0.state) | \($0.title) | \($0.detail)"}
        }
        if logs && !privacyMode {
            lines += ["### Optional logs (review before posting)",store.lines.joined(separator:"\n"),"Recent activity",model.reportText]
        }
        lines.append("\nNot tested means no verified result. Review all text for private information before sharing.")
        return model.privateReport(lines.joined(separator:"\n"),enabled:true)
    }
    var body:some View {
        List {
            Group {
                environmentSection
                if localJB {
                    Section("Connection check results") {
                        previousResults("Local JB discovery")
                        previousResults("Local JB")
                        previousResults("Local helper startup")
                        previousResults("Local save processing")
                        Text("Run all JB diagnostics on the previous screen first. Rerun after changing the console or payload port.").garlicFont(.caption).foregroundStyle(.secondary)
                    }
                    localSaveSection
                } else {
                    generalTestSection
                    Section("Previous connection results") {
                        previousResults("Network")
                        Text("Run all diagnostics on the previous screen to collect network results.").garlicFont(.caption).foregroundStyle(.secondary)
                    }
                }
                if updates.developerAccessGranted && !privacyMode {
                    Section("Live diagnostic log"){
                        ForEach(Array(store.lines.enumerated()),id:\.offset){entry in Text(entry.element).font(.system(.caption,design:.monospaced)).textSelection(.enabled)}
                        if store.lines.isEmpty {Text("No events yet.")}
                        Button("Copy logs"){UIPasteboard.general.string=store.lines.joined(separator:"\n")}
                        Button("Clear diagnostic log",role:.destructive){store.clear()}
                    }
                }
                if localJB {
                    Section {
                        if let url=FeedbackReport.workerIssueURL() {
                            Link(destination:url){Label("Worker Bug Report",systemImage:"arrow.up.right.square")}
                        }
                    }
                } else {
                    Section("Bug report"){
                        if !privacyMode {
                            TextField("Describe what happened (optional)",text:$description,axis:.vertical).lineLimit(2...6)
                            Toggle("Include diagnostic and activity logs",isOn:$logs)
                        }
                        Text("Review the report before sharing. Do not enter account IDs, tokens, console names or other private details.").garlicFont(.caption).foregroundStyle(.secondary)
                        NavigationLink("Preview report"){ScrollView{Text(report).font(.system(.caption,design:.monospaced)).textSelection(.enabled).padding()}.navigationTitle("Report preview")}
                        Button("Copy bug report"){UIPasteboard.general.string=report}
                        if let url=FeedbackReport.issueURL(bug:true,backend:model.useLocalWorker ? "Local JB Worker" : "GarlicSaves",proxyEnabled:!model.proxyAddress.isEmpty) {
                            Text("Preview and copy your report, then paste it into the GitHub issue. Nothing is submitted automatically.").garlicFont(.caption).foregroundStyle(.secondary)
                            Link(destination:url){Label("Open bug report",systemImage:"arrow.up.right.square")}
                        }
                        ShareLink(item:report){Label("Share bug report",systemImage:"square.and.arrow.up")}
                        Button("Export bug report (.txt)"){document=TesterReportDocument(text:report);export=true}
                        if !exportMessage.isEmpty{Text(exportMessage).garlicFont(.caption)}
                    }
                }
            }.listRowBackground(palette.card)
        }.garlicListBackground(palette.background).navigationTitle(LocalizedStringKey(localJB ? "Local JB Tester Diagnostics" : "App Tester Diagnostics"))
        .fileExporter(isPresented:$export,document:document,contentType:.plainText,defaultFilename:"GarlicTransfer-diagnostics"){result in
            switch result {case .success:exportMessage="Report exported.";case .failure:exportMessage="Could not export report."}
        }
        .confirmationDialog("Start live PS5 pairing?",isPresented:$pairConfirm,titleVisibility:.visible){
            Button("Start pairing"){pairingStarted=Date();model.pairConsole()}
            Button("Cancel",role:.cancel){}
        }message:{Text("This runs the real pairing handshake and may save console approval. Follow the normal PS5 transfer instructions.")}
        .confirmationDialog("Use a disposable encrypted save copy?",isPresented:$saveConfirm,titleVisibility:.visible){
            Button("Choose test save"){picker=true}
            Button("Cancel",role:.cancel){}
        }message:{Text("The local worker will decrypt a selected raw save copy and discard the output. No remote upload is made. Start the compatible local helper first.")}
        .fileImporter(isPresented:$picker,allowedContentTypes:[.data],allowsMultipleSelection:false){result in
            if case .success(let files)=result,let file=files.first {model.diagnosticsLocalSave(file)}
        }
        .onChange(of:model.pairingStatus){_,_ in
            if pairingStarted != nil {store.add("Pairing: "+model.pairingStatus)}
        }
        .onChange(of:model.busy){_,busy in
            if !busy,let start=pairingStarted {
                let success=model.pairingStatus.contains("Pairing capture complete")
                store.capture("Live pairing",rows:[.init(title:"Live pairing handshake",state:success ? "Pass" : "Warning",detail:success ? "Console approval saved." : PrivacyText.redact(model.pairingStatus))],started:start)
                pairingStarted=nil
            }
        }
    }
    private var environmentSection:some View {
        Section("Environment") {
            LabeledContent("Device",value:FeedbackReport.hardwareModel)
            LabeledContent(UIDevice.current.userInterfaceIdiom == .pad ? "iPadOS" : "iOS",value:UIDevice.current.systemVersion)
            LabeledContent("Build",value:AppBuild.display)
            if !localJB {
                Picker("Installation method",selection:$install){ForEach(["Unknown","Feather","SideStore","AltStore","Sideloadly","LiveContainer","Other"],id:\.self){Text(LocalizedStringKey($0))}}
            }
            if localJB {
                LabeledContent("Firmware",value:JBFirmware(firmware)?.description ?? model.localized("Unknown"))
                LabeledContent("Payload port",value:String(loaderPort))
            }
        }
    }
    @ViewBuilder private func previousResults(_ name:String)->some View {
        if let rows=store.groups[name] {
            if let date=store.timestamps[name] {
                LabeledContent("Last checked",value:date.formatted(date:.abbreviated,time:.standard))
            }
            ForEach(rows){DiagnosticCheckRow(check:$0)}
        } else {Text("Not tested in this session").foregroundStyle(.secondary)}
    }
    private var localSaveSection:some View {
        Section("Local save processing test") {
            Button("Test disposable local save"){saveConfirm=true}.disabled(blocked || model.localConfig==nil)
            if model.localConfig==nil {
                Text("Select a JB PS5 and verify the worker before testing a save.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            previousResults("Disposable save")
            if model.busy {Button("Cancel active test or work",role:.cancel){model.cancel()}}
            Text("The local worker will decrypt a selected raw save copy and discard the output. No remote upload is made. Start the compatible local helper first.").garlicFont(.caption).foregroundStyle(.secondary)
        }
    }
    private var generalTestSection:some View {
        Section("Feature tests") {
            Button(LocalizedStringKey(running ? "Testing…" : "Run feature tests")){runFeatures()}.disabled(blocked)
            if running {ProgressView();Button("Cancel tests",role:.cancel){checkTask?.cancel()}}
            Text("Temporary file, ZIP round-trip, saved queue, remote connection and public update metadata. No remote job or save upload is created.").garlicFont(.caption).foregroundStyle(.secondary)
            previousResults("Feature tests")
            Button("Test live pairing"){pairConfirm=true}.disabled(blocked || model.selectedConsole==nil || !model.transferBackendReady)
            previousResults("Live pairing")
            if model.busy {Button("Cancel active test or work",role:.cancel){model.cancel()}}
            Text("This runs the real pairing handshake and may save console approval. Follow the normal PS5 transfer instructions.").garlicFont(.caption).foregroundStyle(.secondary)
        }
    }
    private func runFeatures(){
        guard !blocked else{return}
        let started=Date()
        let origin=model.workerOrigin,proxy=OnlineNetworkSettings.savedProxy
        let queue=model.diagnosticsQueueCheck(),pairing=model.diagnosticsPairingCheck()
        running=true
        store.add("Feature tests started")
        checkTask=Task {
            defer{running=false;checkTask=nil}
            var rows=[queue,pairing]
            let local=await Task.detached(priority:.utility){Self.localChecks()}.value
            rows += local
            for row in rows {store.add("\(row.title): \(row.state) — \(row.detail)")}
            if !Task.isCancelled {
                let start=Date()
                do {
                    try await WorkerClient(origin:origin,proxy:proxy).testConnection()
                    rows.append(.init(title:"Remote worker reachability",state:"Pass",detail:"HTTP service responded; authentication and job processing not verified."))
                }catch{rows.append(.init(title:"Remote worker reachability",state:Task.isCancelled ? "Not tested" : "Fail",detail:PrivacyText.redact(error.localizedDescription)))}
                store.add("Remote worker check: \(Int(Date().timeIntervalSince(start)*1000)) ms")
            }
            if !Task.isCancelled {
                do {
                    let latest=try await AppUpdateCheck.latest()
                    rows.append(.init(title:"Public updater metadata",state:latest == nil ? "Warning" : "Pass",detail:latest == nil ? "No public release found." : "Public build metadata available; IPA download and installation not tested."))
                }catch{rows.append(.init(title:"Public updater metadata",state:Task.isCancelled ? "Not tested" : "Fail",detail:PrivacyText.redact(error.localizedDescription)))}
            }
            if Task.isCancelled {rows.append(.init(title:"Test run",state:"Not tested",detail:"Cancelled; remaining tests not run."))}
            store.capture("Feature tests",rows:rows,started:started)
        }
    }
    nonisolated private static func localChecks()->[DiagnosticCheck] {
        var rows:[DiagnosticCheck]=[]
        let fm=FileManager.default,dir=fm.temporaryDirectory.appendingPathComponent(UUID().uuidString,isDirectory:true)
        defer{try? fm.removeItem(at:dir)}
        let bytes=Data("GarlicTransfer diagnostic fixture".utf8)
        do {
            try fm.createDirectory(at:dir,withIntermediateDirectories:true)
            let file=dir.appendingPathComponent("fixture.txt")
            try bytes.write(to:file,options:.atomic)
            guard try Data(contentsOf:file)==bytes else{throw WorkerError.invalid("Fixture read mismatch")}
            try fm.removeItem(at:file)
            rows.append(.init(title:"Storage read/write/delete",state:"Pass",detail:"Temporary fixture round-trip succeeded."))
        }catch{rows.append(.init(title:"Storage read/write/delete",state:"Fail",detail:"Temporary fixture could not be written, read or removed."));return rows}
        do {
            let zip=try SaveOwner.storedZIP([.init(name:"fixture.txt",bytes:bytes)],limit:65536)
            var matches=false
            try SaveOwner.visitArchiveFiles(zip){name,data in if name=="fixture.txt" && data==bytes {matches=true}}
            guard matches else{throw WorkerError.invalid("ZIP fixture mismatch")}
            rows.append(.init(title:"ZIP creation and extraction",state:"Pass",detail:"Generated archive decoded with matching fixture bytes."))
        }catch{rows.append(.init(title:"ZIP creation and extraction",state:"Fail",detail:"Archive fixture round-trip failed."))}
        do {
            let file=dir.appendingPathComponent("queue-fixture.json")
            let fixture=[Item(id:UUID(),filename:"fixture",localPath:"fixture",operation:.decrypt,account:"")]
            try JSONEncoder().encode(fixture).write(to:file,options:.atomic)
            let decoded=try JSONDecoder().decode([Item].self,from:Data(contentsOf:file))
            guard decoded.count==1,decoded.first?.id==fixture.first?.id else{throw WorkerError.invalid("Queue fixture mismatch")}
            rows.append(.init(title:"Queue serialization",state:"Pass",detail:"Isolated queue fixture persisted and reloaded. Real interrupted jobs not simulated."))
        }catch{rows.append(.init(title:"Queue serialization",state:"Fail",detail:"Isolated checkpoint round-trip failed."))}
        return rows
    }
}
