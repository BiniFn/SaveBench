import SwiftUI
import Network
import UIKit
import GarlicCore

@MainActor private final class WorkerLiveLogMonitor:ObservableObject {
    @Published private(set) var lines:[String]=[]
    @Published private(set) var status="Disconnected"
    @Published private(set) var connected=false
    private var connection:NWConnection?
    private var framer=WorkerLogFramer()
    private var receivedBanner=false
    private var deadline:Task<Void,Never>?
    func connect(ip:String,redact:@escaping (String)->String) {
        stop()
        guard let peer=IPv4DiscoveryScope.parse(ip),IPv4DiscoveryScope.isPrivate(peer),
              let port=NWEndpoint.Port(rawValue:9089) else{return}
        lines=[]
        framer=WorkerLogFramer()
        receivedBanner=false
        let conn=NWConnection(host:NWEndpoint.Host(ip),port:port,using:.tcp)
        connection=conn
        connected=true
        status="Connecting to worker…"
        deadline=Task { [weak self,weak conn] in
            do {try await Task.sleep(for:.seconds(10))}catch{return}
            guard let self,let conn,self.connection===conn,!self.receivedBanner else{return}
            self.finish("Worker log stream unavailable")
        }
        conn.stateUpdateHandler={ [weak self,weak conn] state in
            Task { @MainActor in
                guard let self,let conn,self.connection===conn else{return}
                switch state {
                case .ready:self.receive(conn,redact:redact)
                case .failed(_),.waiting(_):self.finish("Worker log stream unavailable")
                case .cancelled:self.stop()
                default:break
                }
            }
        }
        conn.start(queue:.main)
    }
    private func receive(_ conn:NWConnection,redact:@escaping (String)->String) {
        conn.receive(minimumIncompleteLength:1,maximumLength:8192){[weak self,weak conn] data,_,complete,error in
            Task { @MainActor in
                guard let self,let conn,self.connection===conn else{return}
                if let data {
                    var incoming=self.framer.append(data)
                    if !self.receivedBanner,let first=incoming.first {
                        guard first=="Garlic log stream" else{self.finish("Worker log stream unavailable");return}
                        self.receivedBanner=true
                        self.deadline?.cancel();self.deadline=nil
                        self.status="Listening for worker logs"
                        incoming.removeFirst()
                    }
                    if self.receivedBanner,!incoming.isEmpty {
                        self.lines.append(contentsOf:incoming.suffix(200).map(redact))
                        if self.lines.count>200 {self.lines.removeFirst(self.lines.count-200)}
                    }
                }
                if error != nil || complete {self.finish("Disconnected");return}
                self.receive(conn,redact:redact)
            }
        }
    }
    private func finish(_ message:String) {
        stop()
        status=message
    }
    func stop() {
        deadline?.cancel();deadline=nil
        let old=connection
        connection=nil
        old?.stateUpdateHandler=nil
        old?.cancel()
        framer=WorkerLogFramer()
        receivedBanner=false
        connected=false
        status="Disconnected"
    }
    func clear(){lines=[]}
}

@MainActor struct WorkerLiveLogView:View {
    @ObservedObject var model:Model
    @Environment(\.garlicScreenPalette) private var palette
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var monitor=WorkerLiveLogMonitor()
    private var target:String? {
        guard let config=model.localConfig else{return nil}
        if let receipt=model.volunteerReceipt,
           (receipt.ip != config.ip || receipt.hostID != config.hostID.lowercased()) {return nil}
        return config.ip
    }
    var body:some View {
        List {
            Section {
                LabeledContent("Status",value:model.localized(monitor.status))
                if monitor.connected {
                    Button("Disconnect log stream"){monitor.stop()}
                } else {
                    Button("Connect to log stream"){
                        if let target {
                            monitor.connect(ip:target){model.privateReport($0,enabled:true)}
                        }
                    }.disabled(target==nil || scenePhase != .active)
                }
                Text("Live logs require worker v1.7.7 or newer. Use a trusted private network. The stream is unencrypted and unauthenticated. Never expose port 9089 to the internet.").garlicFont(.caption).foregroundStyle(.secondary)
                Text("Only new logs are shown. The last 200 lines stay in memory and are redacted before display. Review before sharing.").garlicFont(.caption).foregroundStyle(.secondary)
            }
            Section {
                if monitor.lines.isEmpty {Text("No log entries yet.").foregroundStyle(.secondary)}
                ForEach(Array(monitor.lines.enumerated()),id:\.offset){entry in
                    Text(verbatim:entry.element).font(.system(.caption,design:.monospaced)).textSelection(.enabled)
                }
            }
            Section {
                Button("Copy Logs"){UIPasteboard.general.string=monitor.lines.joined(separator:"\n")}.disabled(monitor.lines.isEmpty)
                Button("Clear Logs",role:.destructive){monitor.clear()}.disabled(monitor.lines.isEmpty)
            }
        }.garlicListBackground(palette.background)
        .navigationTitle("Live Worker Logs")
        .onDisappear{monitor.stop();monitor.clear()}
        .onChange(of:scenePhase){_,phase in if phase != .active {monitor.stop();monitor.clear()}}
        .onChange(of:target){_,_ in monitor.stop();monitor.clear()}
    }
}
