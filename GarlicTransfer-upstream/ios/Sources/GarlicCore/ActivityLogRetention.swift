import Foundation

public enum ActivityLogRetention:String,CaseIterable,Sendable {
    case threeHours="3 hours"
    case forever="Keep forever"

    /// Time-based retention, not a batch reset. Keep forever has no automatic
    /// age or entry-count limit; the user can still clear the log manually.
    public func retained<T>(_ entries:[T],now:Date,date:(T)->Date)->[T] {
        switch self {
        case .forever:return entries
        case .threeHours:
            let cutoff=now.addingTimeInterval(-3*60*60)
            return entries.filter{date($0)>cutoff}
        }
    }
}
