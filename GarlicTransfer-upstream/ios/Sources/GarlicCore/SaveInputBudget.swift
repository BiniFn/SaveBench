import Foundation
#if os(iOS)
import os
#endif

/// Advisory memory budget, not a promise that iOS will allow an allocation.
/// Leave headroom for UI, network tasks and multiple in-memory ZIP copies.
public enum SaveInputBudget {
    public static func bufferedLimit(ceiling:Int,available:Int)->Int {
        let reserve=64*1024*1024
        return max(0,min(ceiling,max(0,available-reserve)/8))
    }
    public static func currentBufferedLimit(ceiling:Int)->Int {
        #if os(iOS)
        return bufferedLimit(ceiling:ceiling,available:Int(clamping:os_proc_available_memory()))
        #else
        return ceiling
        #endif
    }
    public static func canBuffer(_ bytes:Int,ceiling:Int)->Bool {
        bytes>0 && bytes<=currentBufferedLimit(ceiling:ceiling)
    }
}
