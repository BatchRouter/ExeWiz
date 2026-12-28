import Foundation

struct Report: Encodable {
    let renderer: String
    let execution: String
    let checks: [String: Bool]
    let passed: Int
    let failed: Int
    let untested = 0
    let fps: Double
    let medianMs: Double
    let p95Ms: Double
    let seconds: Double
    let frames: Int
    let intervalsMs: [Double]

    init(result: OLResult, session: OpaquePointer, renderer: String) {
        self.renderer = renderer
        #if targetEnvironment(simulator)
        execution = "iOS Simulator"
        #else
        execution = "iOS device"
        #endif
        checks = ["model": result.model, "timing": result.timing,
                  "shape": result.shape, "image": result.image]
        passed = Int(result.passed)
        failed = 4 - passed
        fps = result.fps
        medianMs = result.medianMs
        p95Ms = result.p95Ms
        seconds = result.seconds
        frames = result.frames
        intervalsMs = (0..<result.frames).map { OLInterval(session, $0) }
    }

    static var url: URL {
        URL.documentsDirectory.appendingPathComponent("orbit-results.json")
    }

    var summary: String {
        "\(passed) passed   \(failed) failed   \(untested) untested"
    }
}
