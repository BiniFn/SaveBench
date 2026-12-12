import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// Caps a JSON reply before appending each delivered chunk.
final class WorkerJSONReply: @unchecked Sendable {
    let limit:Int
    var response:HTTPURLResponse?
    var bytes=Data()
    var failure:Error?
    let completion:CheckedContinuation<(Data,HTTPURLResponse),Error>

    init(limit:Int,completion:CheckedContinuation<(Data,HTTPURLResponse),Error>) {
        self.limit=limit
        self.completion=completion
    }

    static func fits(received:Int,incoming:Int,expected:Int64,limit:Int)->Bool {
        received>=0 && incoming>=0 && received<=limit &&
            incoming<=limit-received && expected<=Int64(limit)
    }
}

final class WorkerRequestCancellation: @unchecked Sendable {
    private let lock=NSLock()
    private var task:URLSessionTask?
    private var cancelled=false

    func start(_ task:URLSessionTask) {
        lock.withLock {
            if cancelled {task.cancel()}
            else {self.task=task;task.resume()}
        }
    }

    func cancel() {
        lock.withLock {cancelled=true;task?.cancel();task=nil}
    }
}
