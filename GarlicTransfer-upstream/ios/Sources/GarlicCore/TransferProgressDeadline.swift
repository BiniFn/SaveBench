import Foundation

/// Advance the idle cutoff on actual I/O without extending the hard deadline.
public struct TransferProgressDeadline {
    private let end:TimeInterval
    private let idle:TimeInterval?
    public private(set) var cutoff:TimeInterval

    public init(now:TimeInterval,remaining:TimeInterval,idle:TimeInterval?) {
        end=now+remaining
        self.idle=idle
        cutoff=min(end,now+(idle ?? remaining))
    }

    public mutating func progressed(at now:TimeInterval) {
        if let idle {cutoff=min(end,now+idle)}
    }
}
