# Prior art, code to study and toolchains

The parts already exist as open source and published work; nobody has put them together as one file format.
ExeWiz ships none of the translators below. It studies them for techniques and reuses the compilers and libraries.

## Systems that "run everywhere" today

| System | Road | What it reaches | Lesson for ExeWiz |
| --- | --- | --- | --- |
| [Cosmopolitan / Actually Portable Executable](https://github.com/jart/cosmopolitan) | One binary that is valid PE, ELF and Mach-O at once | Linux, Mac, Windows and the BSDs, on x86-64 and ARM64 in one fat file (cosmocc); no GUI support | Proves one file can be loaded by every OS. Good for command-line tools; it stops at windows and graphics. A possible trick for one `ewiz` binary on every OS |
| Java (JVM) and .NET | Bytecode on a per-OS runtime | Apps on all desktops | Portability works when the runtime owns the APIs. The runtime is a large dependency, and games rarely use it |
| WebAssembly + [WASI](https://wasi.dev/roadmap) | Neutral bytecode, runtime supplies services through interfaces | Any OS with a Wasm runtime. WASI 0.3 (June 2026) added native async | The best portable base available: many languages compile to it, it is sandboxed, and its interfaces are versioned |
| [wgpu](https://github.com/gfx-rs/wgpu) / WebGPU | One GPU API mapped onto Vulkan, Metal, D3D12 and OpenGL | Native and WebAssembly | A portable graphics layer exists. ExeWiz can expose it instead of inventing one |
| [SDL3](https://wiki.libsdl.org/SDL3/FrontPage) | One C library for windows, input and audio on every OS (zlib licence) | Native apps and many shipped games | The platform layer should wrap SDL3, not reimplement it |
| Wine / Proton, Rosetta, Prism | Translate another platform's build at run time | Windows games on Linux, x64 apps on ARM Macs and ARM Windows | Proves AAA games survive a change of platform. ExeWiz uses no translation at run time; it borrows their idea of forwarding calls to native libraries |
| Unity, Unreal, Godot | One project, an export per platform | Every major platform, including AAA titles | "Pick a target and build" is the workflow developers already know. ExeWiz should be one more export target |

## On-machine compilation: the core idea, already proven at scale

| Project | What it does | What ExeWiz takes |
| --- | --- | --- |
| [Android Runtime (ART)](https://source.android.com/docs/core/runtime) | Apps ship as portable DEX bytecode; the device compiles them with `dex2oat` at install time | The model itself: ship portable, compile native on the device, cache the result |
| [SPIR-V](https://www.khronos.org/spirv/) | Portable intermediate form for GPU programs that Vulkan, OpenGL and OpenCL drivers take in | Games already ship GPU code this way; the same road for CPU code |
| [Wasmtime](https://github.com/bytecodealliance/wasmtime) | WebAssembly runtime with WASI, compiling through the Cranelift code generator (Apache-2.0) | A candidate compiler backend and its WASI host code |
| [WAMR](https://github.com/bytecodealliance/wasm-micro-runtime) | WebAssembly runtime with an AOT compiler (`wamrc`); claims near-native speed | A second backend to benchmark; AOT output format |
| [wasm2c](https://github.com/WebAssembly/wabt/blob/main/wasm2c/README.md) | Turns a Wasm module into C source, compiled by any C compiler | A simple baseline: Wasm through clang shows the best case for speed |
| [Wasm 3.0](https://webassembly.org/news/2025-09-17-wasm-3.0/) | Standard since September 2025: 64-bit memory, multiple memories, GC, typed references, tail calls, exception handling, relaxed SIMD | Memory beyond 4 GiB for large games; C++ exceptions; Java, Kotlin and C# without a bundled runtime |

## Translation projects: studied for technique, not used

| Project | What it does | Technique worth studying |
| --- | --- | --- |
| [FEX](https://github.com/FEX-Emu/FEX) | x86 and x86-64 Linux programs on ARM64 Linux | Forwards OpenGL and Vulkan calls to the host's native libraries to cut overhead: the same idea as ExeWiz's platform layer |
| [Box64](https://github.com/ptitSeb/box64) | x86-64 Linux programs on ARM64, RISC-V and LoongArch | Uses native libc, SDL and OpenGL instead of emulating them |
| [Hangover](https://github.com/AndreRH/hangover) | Windows programs on ARM64 Linux: Wine plus FEX and Box64 | How to split "CPU" from "OS services" cleanly |
| [Darling](https://github.com/darlinghq/darling) | macOS programs on Linux; GUI support is in development, with Metal over Vulkan | Shows how deep a reimplemented OS API goes. Its unfinished GUI is the warning against that road |
| [DXVK](https://github.com/doitsujin/dxvk), [vkd3d-proton](https://github.com/HansKristian-Work/vkd3d-proton), [MoltenVK](https://github.com/KhronosGroup/MoltenVK) | Direct3D 8–11 and 12 on Vulkan; Vulkan on Metal | Graphics API mapping at AAA quality. ExeWiz gets this from wgpu instead, but these are the reference for edge cases |

## Papers

- Jangda et al., ["Not So Fast: Analyzing the Performance of WebAssembly vs. Native Code"](https://www.usenix.org/conference/atc19/presentation/jangda),
  USENIX ATC 2019. Browser Wasm ran 45% (Firefox) and 55% (Chrome) slower than native on SPEC CPU, up to 2.5×.
  Those were browser JITs; part of the study is which costs remain under ahead-of-time compilation.
- Haas et al., "Bringing the Web up to Speed with WebAssembly", PLDI 2017: Wasm's original design paper. Not yet
  re-read for this plan.

**The research question.** How close to native speed can AOT-compiled Wasm get for a game workload, and which costs
remain (bounds checks on memory, indirect-call checks, SIMD width, threads)? Phase 4 measures this before anything
is promised to game developers.

## How each language reaches both tiers

ExeWiz does not write compilers. Each language already has a compiler for every desktop target and, for most, a
WebAssembly target. ExeWiz's job is an adapter per language.

| Language | Prebuilt tier (per target) | Portable tier (Wasm) | Hardest part |
| --- | --- | --- | --- |
| C and C++ | clang, MSVC or GCC per target; Zig's toolchain can cross-compile from one host | wasi-sdk (clang) | Build systems (CMake, MSBuild) and macOS frameworks |
| Rust | `cargo build --target` per triple | `wasm32-wasip2` | Linkers and macOS SDK for cross builds |
| Go | `GOOS`/`GOARCH`, trivial cross-compile without cgo | `GOOS=wasip1` since [Go 1.21](https://go.dev/blog/wasi) | cgo programs lose easy cross-compiling |
| Zig | Built-in cross-compilation to all targets | `wasm32-wasi` | Small ecosystem |
| Java and Kotlin | A trimmed JVM per target (jlink), or GraalVM Native Image per target | Kotlin/Wasm or TeaVM, with Wasm GC | Native Image cannot cross-compile |
| C# / .NET | `dotnet publish -r <RID>` self-contained or NativeAOT; ExeWiz has a `dotnet` helper today | .NET WASI support, experimental | NativeAOT needs the target OS for some targets |
| Python | Embed CPython per target | CPython builds for WASI exist | Native extension wheels per target |
| JavaScript / TypeScript | Bundle a runtime per target, or the existing web tier | JS engines compiled to Wasm; JIT needs the platform compile call | Choice of runtime |
| Swift | Swift toolchains for macOS, Linux and Windows | Swift's Wasm target | Windows and Wasm support are younger |
| Godot, Unity, Unreal | The engine's own export per platform, driven by an ExeWiz plugin | Godot and Unity web exports | Mac exports need a Mac; Unreal has no ExeWiz plugin yet |

The Wasm column marks what exists, not what is ready for graphical apps. Kotlin/Wasm, .NET WASI and Swift Wasm need
a status check before the plan commits to them.
