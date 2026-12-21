import Foundation

struct OrbitError: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

struct Tally {
    private(set) var count = 0
    private let limit: Int

    init(setting: String) throws {
        var raw = setting.utf8.map { $0 }
        if raw.last == 10 {
            raw.removeLast()
            if raw.last == 13 { raw.removeLast() }
        }
        guard (1...3).contains(raw.count), raw.allSatisfy({ (48...57).contains($0) }),
              let n = Int(String(decoding: raw, as: UTF8.self)), (1...999).contains(n)
        else { throw OrbitError("The tally limit must be a number from 1 to 999.") }
        limit = n
    }

    mutating func add() { count = min(limit, count + 1) }
    mutating func undo() { count = max(0, count - 1) }
    mutating func reset() { count = 0 }
}

struct Orbit {
    let angle: Float
    let morph: Float
    let image: SIMD2<Float>

    init(seconds: Double) {
        func triangle(_ period: Double) -> Float {
            let phase = seconds.truncatingRemainder(dividingBy: period) / period
            return Float(1 - abs(2 * phase - 1))
        }
        let phase = seconds.truncatingRemainder(dividingBy: 6) * Double.pi / 3
        angle = Float(phase)
        morph = Float((1 - cos(phase)) / 2)
        image = SIMD2(triangle(4), triangle(3))
    }

    static func asset(_ name: String, _ ext: String) throws -> URL {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext)
        else { throw OrbitError("Missing \(name).\(ext)") }
        return url
    }
}
