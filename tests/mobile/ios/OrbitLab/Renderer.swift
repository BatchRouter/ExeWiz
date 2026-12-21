import MetalKit

struct PixelSample {
    let shape: [UInt32]
    let image: [UInt32]

    init(buffer: MTLBuffer, width: Int, height: Int, strideBytes: Int) {
        let pixels = buffer.contents().assumingMemoryBound(to: UInt32.self)
        func region(_ rows: Range<Int>) -> [UInt32] {
            var values: [UInt32] = []
            for y in stride(from: rows.lowerBound, to: rows.upperBound, by: max(1, rows.count / 60)) {
                for x in stride(from: 0, to: width, by: max(1, width / 100)) {
                    values.append(pixels[y * (strideBytes / 4) + x])
                }
            }
            return values
        }
        let split = Int(Double(height) * 0.71)
        shape = region(0..<split)
        image = region(split..<height)
    }
}

@MainActor final class Renderer {
    private let pipeline: MTLRenderPipelineState
    private let queue: MTLCommandQueue
    private let planet: MTLTexture

    init(device: MTLDevice) throws {
        guard let queue = device.makeCommandQueue(), let library = device.makeDefaultLibrary(),
              let vertex = library.makeFunction(name: "orbitVertex"),
              let fragment = library.makeFunction(name: "orbitFragment")
        else { throw OrbitError("Metal could not load the Orbit shaders.") }
        self.queue = queue
        let config = MTLRenderPipelineDescriptor()
        config.vertexFunction = vertex
        config.fragmentFunction = fragment
        config.colorAttachments[0].pixelFormat = .bgra8Unorm
        pipeline = try device.makeRenderPipelineState(descriptor: config)
        planet = try MTKTextureLoader(device: device).newTexture(
            URL: Orbit.asset("orbit", "png"), options: [.SRGB: false])
        guard planet.width > 0, planet.height > 0 else { throw OrbitError("Empty planet texture.") }
    }

    func draw(_ view: MTKView, orbit: Orbit, capture: Bool) throws -> PixelSample? {
        guard let pass = view.currentRenderPassDescriptor, let drawable = view.currentDrawable,
              let command = queue.makeCommandBuffer(),
              let encoder = command.makeRenderCommandEncoder(descriptor: pass)
        else { throw OrbitError("No Metal render target is available.") }
        let texture = drawable.texture
        let width = texture.width, height = texture.height
        var frame = SIMD4<Float>(Float(width), Float(height), orbit.angle, orbit.morph)
        var travel = orbit.image
        encoder.setRenderPipelineState(pipeline)
        encoder.setFragmentBytes(&frame, length: MemoryLayout<SIMD4<Float>>.stride, index: 0)
        encoder.setFragmentBytes(&travel, length: MemoryLayout<SIMD2<Float>>.stride, index: 1)
        encoder.setFragmentTexture(planet, index: 0)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.endEncoding()

        let rowBytes = (width * 4 + 255) & ~255
        var sample: MTLBuffer?
        if capture {
            guard let buffer = queue.device.makeBuffer(length: rowBytes * height, options: .storageModeShared),
                  let blit = command.makeBlitCommandEncoder()
            else { throw OrbitError("Metal could not allocate frame readback.") }
            blit.copy(from: texture, sourceSlice: 0, sourceLevel: 0,
                      sourceOrigin: MTLOrigin(x: 0, y: 0, z: 0),
                      sourceSize: MTLSize(width: width, height: height, depth: 1),
                      to: buffer, destinationOffset: 0, destinationBytesPerRow: rowBytes,
                      destinationBytesPerImage: 0)
            blit.endEncoding()
            sample = buffer
        }
        command.present(drawable)
        command.commit()
        guard let sample else { return nil }
        // Only the two sampled frames require a synchronous readback.
        command.waitUntilCompleted()
        guard command.status == .completed else {
            throw command.error ?? OrbitError("Metal readback failed.")
        }
        return PixelSample(buffer: sample, width: width, height: height, strideBytes: rowBytes)
    }
}
