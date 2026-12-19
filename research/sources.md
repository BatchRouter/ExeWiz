# Sources

Pages opened for this research on 2026-12-19, and what each was used for.

| Source | Used for |
| --- | --- |
| [Cosmopolitan README](https://github.com/jart/cosmopolitan) | OSes one Actually Portable Executable loads on; CPUs listed (x86 only) |
| [WASI roadmap](https://wasi.dev/roadmap) | WASI 0.3.0 (June 2026) added native async; 0.3.1 August 2026 |
| [Wasm 3.0 announcement](https://webassembly.org/news/2025-09-17-wasm-3.0/) | Feature list: memory64, multiple memories, GC, typed references, tail calls, exception handling, relaxed SIMD |
| [memory64 proposal](https://github.com/WebAssembly/memory64) | Reached phase 4 and merged upstream |
| [shared-everything-threads](https://github.com/WebAssembly/shared-everything-threads) | Thread creation is a draft proposal |
| [wasi-threads](https://github.com/WebAssembly/wasi-threads) | Legacy, superseded by shared-everything-threads |
| [wasi-sockets](https://github.com/WebAssembly/wasi-sockets) | TCP, UDP and name lookup; phase 3, merged into the main WASI repo |
| [flexible-vectors](https://github.com/WebAssembly/flexible-vectors) | Wider SIMD exists only as a prototype |
| [Component model](https://github.com/WebAssembly/component-model) | Linking components; WIT; 0.3.x concurrency, 0.3.3 cooperative threads |
| [Wasmtime](https://github.com/bytecodealliance/wasmtime) | Runtime with WASI, Cranelift backend, Apache-2.0 |
| [Wasmtime native debugging](https://docs.wasmtime.dev/examples-debugging-native-debugger.html) | gdb and lldb on compiled Wasm |
| [WAMR](https://github.com/bytecodealliance/wasm-micro-runtime) | AOT compiler `wamrc`; claims near-native speed |
| [wasm2c](https://github.com/WebAssembly/wabt/blob/main/wasm2c/README.md) | Wasm to C, compiled by a native C compiler |
| [Android Runtime](https://source.android.com/docs/core/runtime) | `dex2oat` compiles apps on the device at install time |
| [SPIR-V](https://www.khronos.org/spirv/) | Portable intermediate form for GPU programs taken in by drivers |
| [SDL3 wiki](https://wiki.libsdl.org/SDL3/FrontPage) | SDL3 released; zlib licence |
| [wgpu](https://github.com/gfx-rs/wgpu) | Native on Vulkan, Metal, D3D12, OpenGL; also runs on WebAssembly |
| [Go WASI blog](https://go.dev/blog/wasi) | `wasip1` port added in Go 1.21 |
| [Zig overview](https://ziglang.org/learn/overview/) | Builds for all supported targets independently of the host |
| [FEX](https://github.com/FEX-Emu/FEX) | x86 to ARM64 Linux; forwards OpenGL and Vulkan to host libraries |
| [Box64](https://github.com/ptitSeb/box64) | x86-64 on ARM64, RISC-V, LoongArch; uses native libc, SDL, OpenGL |
| [Hangover](https://github.com/AndreRH/hangover) | Wine with FEX (64-bit) and Box64 (32-bit) on ARM64 Linux |
| [Darling](https://github.com/darlinghq/darling) | macOS apps on Linux; GUI support in development |
| [DXVK](https://github.com/doitsujin/dxvk) | Direct3D 8–11 on Vulkan |
| [vkd3d-proton](https://github.com/HansKristian-Work/vkd3d-proton) | Direct3D 12 on Vulkan |
| [MoltenVK](https://github.com/KhronosGroup/MoltenVK) | Vulkan on Metal; Apache-2.0; now community-maintained |
| [Not So Fast (USENIX ATC 2019)](https://www.usenix.org/conference/atc19/presentation/jangda) | Browser Wasm 45% / 55% slower than native, up to 2.5× |

## Still to check

- Apple's Xcode and SDK licence, in full, for the Apple-hardware term (the PDF could not be read).
- Status of the Wasm threads proposal (shared memory and atomics); its repo states no phase.
- Current state of Kotlin/Wasm, .NET on WASI and Swift's Wasm target.
- Cosmopolitan's ARM64 support; its README lists only x86.
- Haas et al., PLDI 2017, to re-read for the design rationale.
- Apple's bitcode history (Xcode 14 release notes could not be read), as a lesson on shipping portable code.
