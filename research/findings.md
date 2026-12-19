# Research findings

Checked against primary sources as of 2026-12-19. Where a source could not be opened or read, that is said.

## Speed: about 1.3–2× native today, with known ways to close the gap

Ahead-of-time-compiled Wasm runs CPU-heavy code roughly 1.3 to 2.4 times slower than native, depending on the
compiler. No public study compares a shipped game's Wasm build with its native build, so "near-native for big
games" is plausible but unproven.

| Runtime (2026, libsodium suite) | Slowdown vs native | With wide arithmetic enabled |
| --- | --- | --- |
| WAMR AOT (LLVM) | 1.57× | not reported |
| WasmEdge AOT | 1.74× | not reported |
| Wasmer 7.1 | 2.08× | 1.33× |
| Wasmtime 46 (Cranelift) | 2.41× | 1.46× |

Source: [WebAssembly runtimes in 2026](https://00f.net/2026/06/23/webassembly-runtimes-2026/), a cryptography
benchmark on one AMD laptop CPU at a fixed 2 GHz, so not game code. In browsers, SPEC CPU ran 1.45–1.55× slower,
up to 2.5× ([Jangda et al. 2019](https://ar5iv.arxiv.org/html/1901.09056)).

### Where the time goes

- About twice as many loads and stores as native, 1.8× the instructions, and weaker register allocation: largely
  compiler quality, not the format ([Jangda et al.](https://ar5iv.arxiv.org/html/1901.09056)).
- Memory bounds checks: explicit checks cost 1.2–1.8× compared with guard pages, which need 32-bit memory
  ([Wasmtime docs](https://docs.wasmtime.dev/examples-fast-execution.html)). 64-bit memory loses that trick and costs
  "from just 10% to over 100%" ([SpiderMonkey, 2025](https://spidermonkey.dev/blog/2025/01/15/is-memory64-actually-worth-using.html)).
- Using an x86-64 segment register for the memory base (Segue) removed 44.7% of Wasm's overhead on SPEC CPU 2006;
  it ships in wasm2c, WAMR and Wasmtime, Linux x86-64 only ([ASPLOS 2025](https://vahldiek.github.io/publication/narayan-2025)).
  Figure from the abstract page; the paper PDF could not be read.
- SIMD is fixed at 128 bits. Godot's web build ran a physics test 1.5–2× faster with SIMD on
  ([Godot](https://godotengine.org/article/upcoming-serious-web-performance-boost/)).
- Indirect calls need a table bounds check and a signature check
  ([design rationale](https://github.com/WebAssembly/design/blob/master/Rationale.md)); no isolated measurement found.

### Compile time

- Cranelift's code is about 14% slower than LLVM's, but it compiles about 10× faster
  ([Cranelift README](https://github.com/bytecodealliance/wasmtime/blob/main/cranelift/README.md), citing a third-party paper).
- LLVM-based backends did not finish compiling the 47.5 MB AutoCAD module within 4 hours in a 2020 study; a
  copy-and-patch baseline produced over 300 MB/s of machine code ([arXiv 2011.13127](https://arxiv.org/html/2011.13127)).
- Wasmtime's baseline compiler, Winch, compiled about 6× faster than Cranelift at the median in NEAR's 2026
  production report ([NEAR](https://blog.nearone.org/research/2026/07/01/replacing-nears-contract-vm-with-wasmtime.html)).
- Baseline code runs about 2× slower than optimized code; Firefox compiled 30–60 MB of Wasm per second on desktop
  ([Mozilla, 2018](https://hacks.mozilla.org/2018/01/making-webassembly-even-faster-firefoxs-new-streaming-and-tiering-compiler/)).
  V8's baseline code was 18–70% slower than its optimized code ([V8 Liftoff](https://v8.dev/blog/liftoff)).
- Photoshop on the web cut start-up by about 75% by caching compiled code ([web.dev](https://web.dev/articles/ps-on-the-web)).

### What this changes in the plan

1. Default to 32-bit memory with guard pages; use 64-bit memory only for programs that need more than 4 GiB.
2. Compile in two tiers: a fast baseline compile so the program starts at once, then an optimizing compile in the
   background, cached by file hash.
3. Benchmark Cranelift and LLVM (WAMR) on a real game in Phase 4, with Segue and SIMD on, before saying anything
   about game speed.
4. Describe the portable tier honestly as about 1.5× native today, with the prebuilt tier as the full-speed path.

## Languages: Rust, C/C++ and TinyGo are ready for standalone Wasm now

| Language | Standalone Wasm today | Readiness |
| --- | --- | --- |
| Rust | `wasm32-wasip1`, `-wasip1-threads`, `-wasip2` and `-wasip3` are all Tier 2 with std ([Rust platform support](https://doc.rust-lang.org/rustc/platform-support.html)) | Ready |
| C and C++ | wasi-sdk 35 (Dec 2026): cooperative threads in wasi-libc, exceptions for shared libraries ([releases](https://github.com/WebAssembly/wasi-sdk/releases)) | Ready |
| Go via TinyGo | TinyGo 0.45 builds wasip1 and wasip2; goroutines and channels work ([TinyGo WASI guide](https://tinygo.org/docs/guides/webassembly/wasi/)) | Ready |
| Go (standard) | `GOOS=wasip1` only: single-threaded, no sockets, no wasip2 ([Go wiki](https://go.dev/wiki/WebAssembly)) | With caveats |
| Python | CPython on WASI is Tier 2 and is skipping WASI 0.2 for 0.3 ([PEP 11](https://peps.python.org/pep-0011/)); [componentize-py](https://github.com/bytecodealliance/componentize-py) 0.26 bundles the interpreter | With caveats |
| JavaScript | [StarlingMonkey](https://github.com/bytecodealliance/StarlingMonkey) runs in production at Fastly and Fermyon, shaped for HTTP handlers; [ComponentizeJS](https://github.com/bytecodealliance/ComponentizeJS) is marked experimental | With caveats |
| Kotlin | Kotlin/Wasm is Stable since 2.5.0, but `wasmWasi` has thinner testing and needs an opt-in ([Kotlin docs](https://kotlinlang.org/docs/wasm-overview.html)) | With caveats |
| Swift | Official Swift SDK for Wasm since 6.2, latest 6.4.4; no cross-compiling from Windows hosts ([Swift.org](https://www.swift.org/documentation/articles/wasm-getting-started.html)) | With caveats |
| C# / .NET | [componentize-dotnet](https://github.com/bytecodealliance/componentize-dotnet) is "under heavy development", WASI 0.2 only, on an experimental NativeAOT-LLVM branch | Weak |
| Java | TeaVM 0.17 and J2Wasm target browser-style Wasm GC; no confirmed standalone WASI path | Weak |

**Runtime support.** Wasmtime supports garbage collection, exceptions and 64-bit memory at its top tier. Threads are
a level below, with "known issues with shared memories", and thread creation (shared-everything-threads) is
unimplemented ([Wasmtime proposal status](https://docs.wasmtime.dev/stability-wasm-proposals.html)). The
shared-memory threads proposal is at phase 4; shared-everything-threads is at phase 1
([proposals list](https://github.com/WebAssembly/proposals)). The portable tier should not depend on threads yet.

**Cosmopolitan now builds fat binaries for x86-64 and ARM64** in one file
([cosmocc README](https://github.com/jart/cosmopolitan/blob/master/tool/cosmocc/README.md); release 5.1.0, Dec 2026).
One `ewiz` binary for every OS is a realistic option.

## Graphics: AAA features exist in wgpu only as experimental native extensions

| Feature | wgpu 31 | WebGPU standard |
| --- | --- | --- |
| Subgroups | Available on Vulkan, D3D12, Metal and WebGPU | In the spec |
| Ray queries | Experimental, native-only; documented for Vulkan | Split into two proposals in Oct 2026; no spec yet |
| Ray tracing pipelines | Experimental flag present; Metal support still being decided | Not proposed |
| Mesh shaders | Experimental, native-only on Vulkan, D3D12, Metal; shader translation only on Vulkan | Open proposal; a June 2026 comment says not "anytime soon" |
| Bindless (binding arrays) | Textures native-only on all three; buffers Vulkan only | Under investigation |
| 64-bit atomics | Native-only | Not in the spec |
| Multi-draw indirect count | Native-only, D3D12 and Vulkan 1.2+ | Not in the spec |

Sources: [wgpu Features](https://docs.rs/wgpu/latest/wgpu/struct.Features.html),
[wgpu ray tracing issues](https://github.com/gfx-rs/wgpu/issues?q=is%3Aissue+ray+tracing+metal),
[WebGPU spec](https://www.w3.org/TR/webgpu/), [gpuweb #11053](https://github.com/gpuweb/gpuweb/issues/11053),
[gpuweb #3015](https://github.com/gpuweb/gpuweb/issues/3015).

[SDL3's GPU API](https://wiki.libsdl.org/SDL3/CategoryGPU) covers Vulkan, Direct3D 12 and Metal but needs shaders per
backend, has no validation layer and has "no near-term plans" for ray tracing or mesh shaders.

**What this changes in the plan.** The `gpu` module gets feature levels: a portable baseline every machine has, and
optional extensions (ray queries, mesh shaders, bindless) that a program asks for at start-up and falls back from.
The manifest names the extensions a build needs, so ExeWiz can refuse cleanly on a machine without them.

## Shipping: one signed ExeWiz, then apps compiled on the machine

### Apple

- Apple Developer Program License Agreement, section 2.6: "You agree not to install, use or run the Apple SDKs on
  any non-Apple-branded computer" ([agreement](https://developer.apple.com/support/terms/apple-developer-program-license-agreement/)).
  Prebuilt Mac builds therefore need a Mac.
- Distributing outside the App Store needs the $99-a-year Developer Program, a Developer ID certificate and
  notarization ([Apple Developer Program](https://developer.apple.com/programs/)). Gatekeeper lets unsigned apps open
  only through Settings, Privacy & Security, "Open Anyway" ([Apple support](https://support.apple.com/en-us/102445)).
- **The bitcode lesson.** Xcode 14 deprecated bitcode, and "the App Store no longer accepts bitcode submissions"
  ([Xcode 14 notes](https://developer.apple.com/documentation/xcode-release-notes/xcode-14-release-notes.md)). Apple gave
  no reason there. ExeWiz differs: the user's own ExeWiz recompiles, so it does not depend on a store keeping a
  recompile service.
- Open question: a signed, hardened ExeWiz that writes machine code at run time likely needs Apple's JIT
  entitlement, as browsers do. Not yet checked.

### Windows

- Microsoft's Artifact Signing (formerly Azure Trusted Signing) starts at $9.99 a month. It signs for organizations
  in listed countries, including the EU; individuals must be in the US or Canada
  ([Microsoft FAQ](https://learn.microsoft.com/en-us/azure/artifact-signing/faq)).
- Signed programs still see SmartScreen warnings until they build reputation; unsigned ones get "Windows protected
  your PC" with "Run anyway". Smart App Control on Windows 11 blocks unsigned files without reputation
  ([Microsoft](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)).

**What this changes in the plan.** Signing and notarizing ExeWiz itself becomes a release requirement, since every
portable app runs through it. Whether its signature covers code it compiles on the machine, on each OS, is a
research item for Phase 4. Any paid signing service still needs separate approval.
