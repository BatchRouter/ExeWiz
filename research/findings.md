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
  the paper reports it in wasm2c and WAMR, Linux x86-64 only; Wasmtime's configuration has no Segue option
  ([ASPLOS 2025](https://vahldiek.github.io/publication/narayan-2025)).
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

## Embedding Wasmtime in ExeWiz: a day-one recipe

Wasmtime 51.0.2 (17 Dec 2026) has everything needed to compile once, cache, and load later. The catch is that a
cached build only loads in the exact same Wasmtime version and configuration, and macOS currently needs a broad
permission.

### How compile-and-cache works

- `Engine::precompile_component` turns Wasm into native code; `Component::deserialize_file` loads it later by
  memory-mapping the file ([Engine](https://docs.rs/wasmtime/latest/wasmtime/struct.Engine.html),
  [Module](https://docs.rs/wasmtime/latest/wasmtime/struct.Module.html)).
- Loading is `unsafe`: it must only ever see unmodified output of ExeWiz's own compile. A tampered cache file is a
  memory-safety hole, so ExeWiz verifies a content hash first.
- A cached build loads only in the same Wasmtime version; a mismatch is a safe error. It also checks CPU
  architecture, OS, compiler flags, memory settings and enabled Wasm features
  ([serialization.rs](https://raw.githubusercontent.com/bytecodealliance/wasmtime/main/crates/wasmtime/src/engine/serialization.rs)).
  `Engine::precompile_compatibility_hash` gives one value that says two engines can share builds.

**Cache key:** the Wasm file's hash, the Wasmtime version, the compatibility hash, the CPU feature set, and
ExeWiz's own cache-format version. Any mismatch means recompile; every Wasmtime upgrade empties the cache.

### Settings

- Cranelift at speed optimization; defaults reserve 4 GiB per memory with a 32 MiB guard, which gives the fast
  guard-page bounds checks ([Config](https://docs.rs/wasmtime/latest/wasmtime/struct.Config.html)).
- Winch, the fast baseline compiler, is not tiered with Cranelift: a module uses one or the other. It lacks garbage
  collection and relaxed SIMD and cannot use epoch interruption ([stability tiers](https://docs.wasmtime.dev/stability-tiers.html)).
- To stop a hung program: epoch interruption (a timer thread, cheap) with Cranelift.
- Pulley, Wasmtime's portable interpreter, is a fallback only for machines that refuse executable memory.
- Platform tiers: x86-64 Windows, macOS and Linux are Tier 1; ARM64 macOS and Linux are Tier 2; ARM64 Windows is
  Tier 3.
- Size: a stripped runtime-only build is about 1–2 MB ([minimal builds](https://docs.wasmtime.dev/examples-minimal.html));
  with the Cranelift compiler included it is larger and must be measured.

### Operating systems

- **macOS:** Wasmtime maps code without `MAP_JIT`, so Apple's narrow `allow-jit` entitlement alone crashes. A
  notarized ExeWiz needs `allow-unsigned-executable-memory` until
  [Wasmtime issue #11989](https://bytecodealliance.github.io/zulip-archive/stream/225357-git-wasmtime/topic/wasmtime.20.2F.20issue.20.2311989.20Support.20mmap.20flag.20MAP_JIT.20for.20MACOS.html)
  is fixed; the patch is unmerged. Apple explains these entitlements in a
  [DTS forum answer](https://developer.apple.com/forums/thread/776290).
- **Windows:** Arbitrary Code Guard is opt-in, so a normal app can run generated code
  ([Microsoft](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_dynamic_code_policy)).
  Smart App Control blocks unsigned apps ([Microsoft](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview));
  whether it inspects generated code is undocumented.
- **Linux:** Wasmtime maps writable, then switches to executable: the pattern SELinux's `execmem` rule allows.
  Still to be tested on Fedora with SELinux enforcing.

### Day-one steps

1. Add `wasmtime` with Cranelift and the component model, pinned to one exact version.
2. One shared configuration for compiling and loading.
3. On first launch, compile on a background thread, write to a temp file, rename into the cache, store its hash.
4. On later launches, check the hash, then load; on any error, delete and recompile.
5. Generate host bindings for ExeWiz's interfaces with `wasmtime::component::bindgen!`; use WASI 0.2 (`p2`) and
   leave 0.3 until Wasmtime marks it stable.
6. Run an epoch timer so no program can freeze ExeWiz; cap memory per program.
7. Sign each OS build: notarized with the macOS entitlement above, trusted-CA signed on Windows.

## Graphics, window, input and audio: adopt wasi-gfx, define the rest

An open-source project already runs graphical Wasm components natively with Wasmtime and wgpu:
[wasi-gfx-runtime](https://github.com/wasi-gfx/wasi-gfx-runtime) (Rust, Apache-2.0, v0.7.0, updated Dec 2026). It is
close to the platform layer this plan describes, with winit where ExeWiz plans SDL3.

| Area | Use | Status | Source |
| --- | --- | --- | --- |
| GPU | `wasi:webgpu`, a WIT mirror of the WebGPU API; shaders in WGSL | Phase 2 WASI proposal, `0.3.0-rc.2`, moving to WASI 0.3 | [wasi-gfx](https://github.com/WebAssembly/wasi-gfx) |
| C and C++ guests | `webgpu.h` implemented on top of `wasi:webgpu` | Small project with triangle and compute examples | [wasi-webgpu-headers](https://github.com/wasi-gfx/wasi-webgpu-headers) |
| Rust guests | A wgpu fork with a `wasi:webgpu` backend | Fork | [wasi-gfx/wgpu](https://github.com/wasi-gfx/wgpu) |
| Window and surface | `wasi-gfx:surface` 0.2: resize, frame, keyboard (W3C key codes), pointer position | Outside WASI so it can change quickly | [surface.wit](https://raw.githubusercontent.com/wasi-gfx/wasi-gfx/main/packages/surface/wit/surface.wit), [blog](https://wasi-gfx.dev/blog/posts/future-of-wasi-gfx/) |
| Gamepads, touch, mouse buttons and wheel, text input, clipboard | ExeWiz defines these | No standard exists | [WASI proposals](https://raw.githubusercontent.com/WebAssembly/WASI/main/docs/Proposals.md) |
| Audio | ExeWiz defines a small PCM output and input stream on SDL3 | No WASI proposal | same |
| Files, clocks, random, sockets | WASI 0.2, then 0.3 | Standard | [WASI](https://wasi.dev/roadmap) |

**Shaders.** WGSL is the safe choice: `wasi:webgpu` follows the browser API, which takes WGSL. Naga reads WGSL,
SPIR-V and GLSL and writes SPIR-V, Metal, HLSL and GLSL ([Naga](https://raw.githubusercontent.com/gfx-rs/wgpu/trunk/naga/README.md)).

**What does not carry over.** SDL3 targets Wasm only through Emscripten in browsers
([SDL platforms](https://github.com/libsdl-org/SDL/blob/main/docs/README-platforms.md)); it belongs on ExeWiz's side.
Emscripten's standalone mode still emits WebGL and Web Audio imports
([Emscripten](https://github.com/emscripten-core/emscripten/wiki/WebAssembly-Standalone)), and no runtime was found
that runs browser-built Emscripten games natively. Today's Unity, Godot and raylib web exports do not run as-is.

**What this changes in the plan.** ExeWiz adopts `wasi:webgpu` and `wasi-gfx:surface`, studies wasi-gfx-runtime as
its reference host, and writes its own WIT packages only for input beyond keyboard and pointer, audio, lifecycle
and permissions. Versions are pinned in the manifest. ExeWiz does its own tiering: a Winch build starts the first
launch, and a Cranelift build replaces it in the cache for later launches.

## Developer workflow: the tools exist, and a first game runs in a week

| Step | Tool | Note |
| --- | --- | --- |
| Interfaces | WIT files; [wit-bindgen](https://github.com/bytecodealliance/wit-bindgen) 0.64 for Rust, C, C++, C#, Go, D and Zig | TinyGo bindings unmaintained, Java (TeaVM) removed; CLI marked unstable |
| Rust guest | `cargo build --target wasm32-wasip2` with `wit_bindgen::generate!` | [cargo-component](https://github.com/bytecodealliance/cargo-component) is deprecated; a release adder component is about 16 KB ([Rust guide](https://component-model.bytecodealliance.org/language-support/building-a-simple-component/rust.html)) |
| C guest | `wit-bindgen c`, then wasi-sdk's `wasm32-wasip2-clang` | [C guide](https://component-model.bytecodealliance.org/language-support/building-a-simple-component/c.html) |
| Other guests | `componentize-go`, `componentize-py`, `jco componentize`, `componentize-dotnet` | A JS component carries its engine: about 10.6 MiB ([JS guide](https://component-model.bytecodealliance.org/language-support/building-a-simple-component/javascript.html)) |
| Inspect and combine | `wasm-tools component wit`; `wac plug` | [wasm-tools](https://github.com/bytecodealliance/wasm-tools), [composing](https://component-model.bytecodealliance.org/composing-and-distributing/composing.html) |
| Debug | gdb or lldb on `wasmtime run -D debug-info`; guest-only lldb over `wasmtime run -g` | [native debugger](https://docs.wasmtime.dev/examples-debugging-native-debugger.html), [guest debugging](https://docs.wasmtime.dev/examples-debugging-guest.html) |
| Profile | `--profile=perfmap` or `jitdump` with perf; `--profile=guest` for the Firefox Profiler; VTune and samply | [profiling](https://docs.wasmtime.dev/examples-profiling.html) |
| Publish and sign | `wkg` pushes OCI artifacts; Ed25519 signatures in custom sections, `wasmsign2` as a proof of concept | [wasm-pkg-tools](https://github.com/bytecodealliance/wasm-pkg-tools), [Signatures.md](https://github.com/WebAssembly/tool-conventions/blob/main/Signatures.md) |

**Games outside the browser.** The only confirmed standalone port found is Fastly's software-rendered Doom on its
edge platform ([Fastly](https://quic.fastly.com/blog/compute-edge-porting-the-iconic-video-game-doom)). Bevy targets
browser Wasm ([Bevy cheatbook](https://bevy-cheatbook.github.io/platforms/wasm.html)); raylib, Godot and Unity web
builds use Emscripten and browser APIs.

### A first week

1. Install Rust with `wasm32-wasip2`, wasm-tools, Wasmtime and wasi-sdk.
2. Write `wit/game.wit`: imports for a pixel buffer, input and a clock; exports `init` and `frame(dt)`. Start with a
   software pixel buffer, then move to `wasi:webgpu`.
3. Build the same game as a Rust guest and a C guest; check both match the world with `wasm-tools component wit`.
4. Start the host from the component-model book's Rust example host, then add ExeWiz's imports.
5. In CI, run both guests for a fixed number of frames and compare a hash of the final frame; pin tool versions.
6. Measure size and time per frame, and list the imports a real engine port would need.

## History and security: what ended earlier formats, and where the risk is now

| Format | What happened | Lesson for ExeWiz |
| --- | --- | --- |
| Google PNaCl (2013–2017) | Ran well only in Chrome; Google cited low usage and Wasm's cross-browser momentum; threads were the gap to close first ([announcement](https://groups.google.com/g/native-client-discuss/c/yqkC4-n2FTQ), [migration guide](https://chromium.googlesource.com/chromium/src/+/bea8413b42e5a4e23268e186667c0fc8f0cd0880/native_client_sdk/src/doc/migration/index.rst)) | ExeWiz ships its own runtime, so no browser decides its fate; threads remain the same gap |
| ANDF (OSF, 1989) | Chosen from 15 proposals, released only as snapshots, never shipped commercially ([summary](https://en.wikipedia.org/wiki/Architecture_Neutral_Distribution_Format)) | A format nobody adopts dies; build on Wasm's existing compilers |
| FatELF (2009) | Several ELF builds in one file; dropped after kernel maintainers frowned on it and glibc rejection was expected ([author's note](https://icculus.org/finger/icculus?date=2009-11-03)) | ExeWiz needs no OS change; adoption is still the risk |
| LLVM bitcode | C and C++ cannot be compiled to platform-independent bitcode, since ABIs are defined in C ([LLVM FAQ](https://llvm.org/docs/FAQ.html)) | Wasm's core has no platform ABI; pin WASI and component versions |
| Java applets, Silverlight | Ended with browser plugins; Silverlight support ended 12 Oct 2021 ([Microsoft](https://learn.microsoft.com/lifecycle/products/silverlight-5)) | Don't depend on a host someone else can remove |
| Rosetta | Kept through macOS 27, then limited to some older games ([Apple](https://support.apple.com/en-us/102527)) | Translation layers get retired; compiling on the machine needs none |

**Wasmtime's security record.** [RustSec](https://rustsec.org/packages/wasmtime.html) lists 94 advisories for the
`wasmtime` crate. The serious ones were compiler bugs that let guest code escape:

| Date | Advisory | Severity | Cause |
| --- | --- | --- | --- |
| Mar 2023 | [CVE-2023-26489](https://rustsec.org/advisories/RUSTSEC-2023-0090.html) | 9.9 critical | Out-of-bounds memory access on x86-64 |
| Apr 2026 | [CVE-2026-34971](https://rustsec.org/advisories/RUSTSEC-2026-0096.html) | 9 critical | Miscompiled memory access on ARM64 Cranelift |
| Apr 2026 | [CVE-2026-34987](https://rustsec.org/advisories/RUSTSEC-2026-0095.html) | 9 critical | Winch compiler memory access escape |
| Aug 2026 | [CVE-2026-115392](https://rustsec.org/advisories/RUSTSEC-2026-0269.html) | 8.8 high | WASI filesystem escape through trailing slashes |
| Dec 2026 | [RUSTSEC-2026-0692](https://rustsec.org/advisories/RUSTSEC-2026-0692.html) | 7.7 high | Winch table operations corrupt host memory |

The project fuzzes continuously, compares output against V8, and has verified parts of the ARM64 compiler (Crocus,
ASPLOS 2024) ([Bytecode Alliance](https://bytecodealliance.org/articles/security-and-correctness-in-wasmtime),
[Crocus](https://par.nsf.gov/biblio/10546563-lightweight-modular-verification-webassembly-native-instruction-selection)).
Disclosure follows a short embargo ([policy](https://bytecodealliance.org/security)). Spectre mitigations cover
indirect calls and table jumps; a December 2026 advisory found bulk memory operations unguarded
([Wasmtime security](https://docs.wasmtime.dev/security.html)).

### What this changes in the plan

1. Track Wasmtime security releases and ship ExeWiz updates promptly; a stale ExeWiz is a stale sandbox.
2. Use only Tier 1 features by default. Winch produced several 2026 escapes, so ExeWiz uses it only for the
   first-launch build and moves to Cranelift as soon as that is cached.
3. Fuzz ExeWiz's own host functions; that layer had escapes too.
4. Give each program the smallest set of folders and permissions, with memory caps.
5. Treat side channels as unsolved: programs from unknown authors may need a process of their own.
