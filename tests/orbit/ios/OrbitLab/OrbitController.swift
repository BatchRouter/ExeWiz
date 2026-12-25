import MetalKit
import UIKit

final class OrbitController: UIViewController, MTKViewDelegate {
    private let canvas = MTKView(frame: .zero, device: nil)
    private let run = UIButton(type: .system)
    private let count = UILabel()
    private let stats = UILabel()
    private let status = UILabel()
    private let deviceLabel = UILabel()
    private var orbit: Orbit?
    private var renderer: Renderer?
    private var automate = ProcessInfo.processInfo.arguments.contains("--self-test")
    private let accent = UIColor(red: 0.40, green: 0.93, blue: 0.82, alpha: 1)

    override func viewDidLoad() {
        super.viewDidLoad()
        buildLayout()
        do {
            if FileManager.default.fileExists(atPath: Report.url.path) {
                try FileManager.default.removeItem(at: Report.url)
            }
            guard let device = MTLCreateSystemDefaultDevice() else {
                throw OrbitError("This device does not offer Metal.")
            }
            renderer = try Renderer(device: device)
            canvas.device = device
            canvas.colorPixelFormat = .bgra8Unorm
            canvas.framebufferOnly = false
            canvas.preferredFramesPerSecond = 60
            canvas.delegate = self
            deviceLabel.text = "C++   /   Metal   /   " + device.name
            orbit = try Orbit()
            canvas.isPaused = false
        } catch { stop(error) }
    }

    private func stop(_ error: Error) {
        canvas.isPaused = true
        run.isEnabled = false
        status.textColor = .systemOrange
        status.text = error.localizedDescription
        print("Orbit Lab failed: \(error.localizedDescription)")
    }

    private func buildLayout() {
        view.backgroundColor = UIColor(red: 0.035, green: 0.06, blue: 0.11, alpha: 1)
        let scroll = UIScrollView()
        scroll.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(scroll)
        let title = UILabel()
        title.font = .boldSystemFont(ofSize: 30)
        title.text = "Orbit Lab"
        title.textColor = .white
        run.configuration = .filled()
        run.configuration?.baseBackgroundColor = accent
        run.configuration?.baseForegroundColor = .black
        run.configuration?.title = "Run all tests"
        run.addTarget(self, action: #selector(startTests), for: .touchUpInside)
        run.heightAnchor.constraint(greaterThanOrEqualToConstant: 46).isActive = true
        let header = UIStackView(arrangedSubviews: [title, UIView(), run])
        header.alignment = .center
        canvas.isPaused = true
        canvas.layer.cornerRadius = 16
        canvas.clipsToBounds = true
        canvas.isAccessibilityElement = true
        canvas.accessibilityLabel = "Rotating cube rounding into a sphere above a moving planet"
        count.text = "Tally    0"
        count.textColor = .white
        count.font = .monospacedDigitSystemFont(ofSize: 26, weight: .semibold)
        count.accessibilityTraits.insert(.updatesFrequently)
        let controls = UIStackView()
        controls.distribution = .fillEqually
        controls.spacing = 12
        for (name, action) in [("Add", #selector(add)), ("Undo", #selector(decrement)), ("Reset", #selector(reset))] {
            let button = UIButton(type: .system)
            button.configuration = .tinted()
            button.tintColor = accent
            button.configuration?.title = name
            button.addTarget(self, action: action, for: .touchUpInside)
            controls.addArrangedSubview(button)
        }
        controls.heightAnchor.constraint(equalToConstant: 48).isActive = true
        for label in [status, stats, deviceLabel] {
            label.font = .monospacedDigitSystemFont(ofSize: 15, weight: .medium)
            label.textColor = .lightGray
            label.numberOfLines = 0
        }
        status.textColor = accent
        status.text = "4 untested"
        stats.text = "Waiting for frames"
        let content = UIStackView(arrangedSubviews: [header, deviceLabel, canvas, count, controls, stats, status])
        content.axis = .vertical
        content.spacing = 14
        content.translatesAutoresizingMaskIntoConstraints = false
        scroll.addSubview(content)
        let safe = view.safeAreaLayoutGuide
        let guide = scroll.contentLayoutGuide
        let size = canvas.heightAnchor.constraint(equalTo: scroll.frameLayoutGuide.heightAnchor, multiplier: 0.52)
        size.priority = .defaultHigh
        NSLayoutConstraint.activate([
            scroll.topAnchor.constraint(equalTo: safe.topAnchor),
            scroll.bottomAnchor.constraint(equalTo: safe.bottomAnchor),
            scroll.leadingAnchor.constraint(equalTo: safe.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: safe.trailingAnchor),
            content.topAnchor.constraint(equalTo: guide.topAnchor, constant: 14),
            content.bottomAnchor.constraint(equalTo: guide.bottomAnchor, constant: -14),
            content.leadingAnchor.constraint(equalTo: guide.leadingAnchor, constant: 18),
            content.trailingAnchor.constraint(equalTo: guide.trailingAnchor, constant: -18),
            content.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -36),
            canvas.heightAnchor.constraint(greaterThanOrEqualToConstant: 240), size
        ])
    }

    @objc private func add() { change(1) }
    @objc private func decrement() { change(-1) }
    @objc private func reset() { change(0) }

    private func change(_ step: Int32) {
        guard let orbit else { return }
        count.text = "Tally    \(OLChange(orbit.session, step))"
    }

    @objc private func startTests() {
        guard let orbit, OLBegin(orbit.session) else { return }
        run.isEnabled = false
        status.text = "Measuring one six-second cycle…"
    }

    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) {}

    func draw(in view: MTKView) {
        guard let renderer, let orbit, view.window != nil,
              view.drawableSize.width > 0, view.drawableSize.height > 0 else { return }
        let pose = OLNextFrame(orbit.session)
        do {
            try renderer.draw(view, pose: pose, session: orbit.session)
            stats.text = String(format: "%.1f FPS     %.1f s", pose.fps, pose.seconds)
            let result = OLFinishFrame(orbit.session)
            if automate && pose.seconds > 0.5 {
                automate = false
                startTests()
            }
            if result.finished {
                let report = Report(result: result, session: orbit.session, renderer: view.device?.name ?? "Metal")
                let data = try JSONEncoder().encode(report)
                try data.write(to: Report.url, options: .atomic)
                let detail = report.checks.keys.sorted().map {
                    "\($0.capitalized) \(report.checks[$0] == true ? "✓" : "×")"
                }.joined(separator: "   ")
                status.text = report.summary + String(format: "\nMedian %.1f ms    p95 %.1f ms\n", report.medianMs, report.p95Ms) + detail
                status.textColor = report.failed == 0 ? accent : .systemOrange
                print("Orbit Lab \(report.summary)")
                run.isEnabled = true
            }
        } catch { stop(error) }
    }
}
