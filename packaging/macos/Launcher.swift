import AppKit

// Finder delivers a document event to the bundle executable. The portable Rust
// launcher takes a regular file argument on every platform.
final class Launcher: NSObject, NSApplicationDelegate {
    private var receivedFiles = false
    private let packageExtensions: Set<String> = ["ewz", "ewiz"]

    private func isPackage(_ path: String) -> Bool {
        packageExtensions.contains(URL(fileURLWithPath: path).pathExtension.lowercased())
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        if receivedFiles { return }

        let paths = CommandLine.arguments.dropFirst().filter(isPackage)
        if paths.isEmpty {
            // Finder can deliver the first openFiles event just after startup.
            DispatchQueue.main.asyncAfter(deadline: .now() + .milliseconds(350)) { [self] in
                if !receivedFiles {
                    receivedFiles = true
                    _ = start(nil)
                    NSApp.terminate(nil)
                }
            }
        } else {
            receivedFiles = true
            for path in paths { _ = start(path) }
            NSApp.terminate(nil)
        }
    }

    func application(_ sender: NSApplication, openFiles filenames: [String]) {
        receivedFiles = true
        var succeeded = true
        for path in filenames {
            if !isPackage(path) || !start(path) { succeeded = false }
        }
        sender.reply(toOpenOrPrint: succeeded ? .success : .failure)
        DispatchQueue.main.async { sender.terminate(nil) }
    }

    @discardableResult
    private func start(_ path: String?) -> Bool {
        guard let executable = Bundle.main.url(forAuxiliaryExecutable: "ExeWiz-ui") else {
            showError("The ExeWiz app bundle is missing its launcher.")
            return false
        }
        let process = Process()
        process.executableURL = executable
        if let path { process.arguments = [path] }
        do {
            try process.run()
            return true
        } catch {
            showError(error.localizedDescription)
            return false
        }
    }

    private func showError(_ message: String) {
        NSApp.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "Could not open ExeWiz"
        alert.informativeText = message
        alert.runModal()
    }
}

let app = NSApplication.shared
let launcher = Launcher()
app.delegate = launcher
app.setActivationPolicy(.accessory)
app.run()
