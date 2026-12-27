// Observe only the app launched from this test's private ExeWiz runtime tree.
import AppKit
import CoreGraphics

let root = URL(fileURLWithPath: CommandLine.arguments[1]).resolvingSymlinksInPath().path + "/"
let deadline = ProcessInfo.processInfo.systemUptime + 40
var firstSeen: [Int: Double] = [:]
while ProcessInfo.processInfo.systemUptime < deadline {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements],
                                         kCGNullWindowID) as? [[String: Any]] ?? []
    for window in list {
        guard let pid = window[kCGWindowOwnerPID as String] as? Int32,
              let app = NSRunningApplication(processIdentifier: pid),
              let path = app.executableURL?.resolvingSymlinksInPath(),
              path.path.hasPrefix(root),
              window[kCGWindowLayer as String] as? Int == 0,
              let number = window[kCGWindowNumber as String] as? Int,
              let bounds = window[kCGWindowBounds as String] as? [String: Any],
              let width = bounds["Width"] as? NSNumber, width.intValue >= 200,
              let height = bounds["Height"] as? NSNumber, height.intValue >= 120 else { continue }
        let now = ProcessInfo.processInfo.systemUptime
        if firstSeen[number] == nil { firstSeen[number] = now }
        guard now - firstSeen[number]! >= 1 else { continue }
        if !app.terminate() { throw NSError(domain: "Could not request an app quit", code: 1) }
        let timeout = ProcessInfo.processInfo.systemUptime + 10
        while !app.isTerminated && ProcessInfo.processInfo.systemUptime < timeout {
            RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.1))
        }
        if !app.isTerminated { throw NSError(domain: "App did not quit normally", code: 2) }
        let result: [Any] = [path.lastPathComponent, width.intValue, height.intValue]
        FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: result))
        exit(0)
    }
    RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.2))
}
throw NSError(domain: "No visible window from the staged app", code: 3)
