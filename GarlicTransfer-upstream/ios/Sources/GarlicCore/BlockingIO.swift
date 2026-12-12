import Foundation
import Dispatch

/// Runs synchronous I/O off Swift's cooperative executor. The caller waits
/// for the work to unwind before releasing resources such as file descriptors.
public enum BlockingIO {
    private final class Cancellation: @unchecked Sendable {
        private let lock=NSLock()
        private var cancelled=false
        func cancel() {lock.withLock {cancelled=true}}
        func check() throws {if lock.withLock({cancelled}) {throw CancellationError()}}
    }

    @TaskLocal private static var cancellation:Cancellation?

    public static func checkCancellation()throws {
        try Task.checkCancellation()
        try cancellation?.check()
    }

    public static func run<T:Sendable>(_ work:@escaping @Sendable ()throws->T)async throws->T {
        let state=Cancellation()
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                DispatchQueue.global(qos:.utility).async {
                    continuation.resume(with:Result {
                        try $cancellation.withValue(state) {
                            try checkCancellation()
                            return try work()
                        }
                    })
                }
            }
        } onCancel: {
            state.cancel()
        }
    }
}
