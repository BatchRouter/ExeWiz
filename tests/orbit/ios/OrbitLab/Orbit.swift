import Foundation

struct OrbitError: LocalizedError {
    let message: String
    init(_ message: String) { self.message = message }
    var errorDescription: String? { message }
}

final class Orbit {
    let session: OpaquePointer

    init() throws {
        let data = try Data(contentsOf: Self.asset("limit", "txt"))
        guard let session = data.withUnsafeBytes({ OLCreate($0.baseAddress, $0.count) })
        else { throw OrbitError("The tally limit must be a number from 1 to 999.") }
        self.session = session
    }

    deinit { OLDestroy(session) }

    static func asset(_ name: String, _ ext: String) throws -> URL {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext)
        else { throw OrbitError("Missing \(name).\(ext)") }
        return url
    }
}
