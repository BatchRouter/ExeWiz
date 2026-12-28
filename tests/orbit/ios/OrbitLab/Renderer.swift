import MetalKit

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

    func draw(_ view: MTKView, pose: OLFrame, session: OpaquePointer) throws {
        guard let pass = view.currentRenderPassDescriptor, let drawable = view.currentDrawable,
              let command = queue.makeCommandBuffer(),
              let encoder = command.makeRenderCommandEncoder(descriptor: pass)
        else { throw OrbitError("No Metal render target is available.") }
        let texture = drawable.texture
        let width = texture.width, height = texture.height
        var frame = SIMD4<Float>(Float(width), Float(height), pose.angle, pose.morph)
        var travel = SIMD2<Float>(pose.x, pose.y)
        encoder.setRenderPipelineState(pipeline)
        encoder.setFragmentBytes(&frame, length: MemoryLayout<SIMD4<Float>>.stride, index: 0)
        encoder.setFragmentBytes(&travel, length: MemoryLayout<SIMD2<Float>>.stride, index: 1)
        encoder.setFragmentTexture(planet, index: 0)
        encoder.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
        encoder.endEncoding()

        let rowBytes = (width * 4 + 255) & ~255
        var sample: MTLBuffer?
        if pose.capture {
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
        guard let sample else { return }
        // Only the three sampled frames require a synchronous readback.
        command.waitUntilCompleted()
        guard command.status == .completed else {
            throw command.error ?? OrbitError("Metal readback failed.")
        }
        OLReadPixels(session, sample.contents(), width, height, rowBytes)
    }
}
