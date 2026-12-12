import Foundation

/// Process-local, monotonic permission UI cache. This is never an authorization grant.
public struct PublishingAccessCache:Sendable {
    public enum Result:Equatable,Sendable {case allowed,denied,unavailable}
    public let result:Result
    private let checkedAt:TimeInterval
    public init(result:Result,checkedAt:TimeInterval) {
        self.result=result;self.checkedAt=checkedAt
    }
    public func isFresh(at now:TimeInterval)->Bool {
        let lifetime:TimeInterval
        switch result {
        case .allowed:lifetime=600
        case .denied:lifetime=60
        case .unavailable:lifetime=30
        }
        return now>=checkedAt && now-checkedAt<lifetime
    }
}
