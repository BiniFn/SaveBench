/// An orderly EOF only acknowledges the end of a stream at a record
/// boundary. An empty body, reset or poll hang-up cannot substitute for it.
public enum TransferSocketClosure: Equatable, Sendable {
    case eof(bytesRead:Int), transport

    public func isCleanHeaderEOF(readingHeader:Bool)->Bool {
        readingHeader && self == .eof(bytesRead:0)
    }
}
