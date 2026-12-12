import Foundation

/// Monotonic pre-payload idle timer; key requests suspend the idle countdown.
public struct UploadIdleWatch:Sendable {
    public enum Decision:Equatable,Sendable {case none, warn, stop}
    private var last:TimeInterval?
    private var keyRequests=0
    private var started=false
    private var warned=false
    public init(){}
    public mutating func activity(at now:TimeInterval) {last=now;warned=false}
    public mutating func beginKeys(){keyRequests+=1}
    public mutating func endKeys(at now:TimeInterval){keyRequests=max(0,keyRequests-1);activity(at:now)}
    public mutating func beginPayload(){started=true}
    public mutating func check(at now:TimeInterval)->Decision {
        guard !started,keyRequests==0,let last else{return .none}
        if now-last>=360{return .stop}
        if now-last>=60 && !warned {warned=true;return .warn}
        return .none
    }
}
public struct UploadDestination:Codable,Hashable,Sendable {
    public let title:String
    public let account:String
    public init(title:String,account:String){self.title=title;self.account=account}
}
