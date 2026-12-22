# Plan: one .ewz that runs natively on every machine

> This is the original Wasm and native payload proposal. The [source-only native study](reports/Native%20execution%20for%20ExeWiz.md) supersedes that direction for the new format and records which targets have run.

## Summary

The goal: a developer writes software in any language, picks **ewz** as the build target, and gets one file that
runs like a real program on Windows, macOS and Linux, on Intel and ARM machines. That includes full games.

One file of finished machine code cannot run on every CPU and OS. So the `.ewz` carries code in a portable form,
and ExeWiz **compiles it into real native machine code on each machine**, once, then caches it. The program then
runs natively: no emulator, no Wine, no Rosetta, no interpreter. Android, every GPU driver and WebAssembly
runtimes already work this way. The plan has three parts:

1. **Portable tier: one build, native everywhere.** Any language compiles to WebAssembly. On first launch ExeWiz
   compiles that to native code for the machine's CPU and links it to ExeWiz's native platform layer for windows,
   input, audio, GPU and files. This is the format the goal asks for.
2. **Prebuilt native tier: ship today, full speed.** `ewiz build` also drives each language's own compiler per
   target and packs those builds into the same file. ExeWiz 0.5 already runs these. It serves as the fast path
   while the portable tier matures, and for programs that need something the portable tier lacks.
3. **One SDK for both.** The same ExeWiz platform API works in either tier, so a project moves between them
   without a rewrite.

ExeWiz 0.5 already carries native builds for six targets and runs Lua and command-line WebAssembly. What's
missing is the on-machine compiler, the native platform layer it links to, the SDKs per language, and the build
orchestration. Whether large games reach full speed in the portable tier is the central research question; the
plan says how to measure it.

## Why one compiled program does not run everywhere

An `.exe` is machine code for one CPU family, written against one operating system's services, packed in that
OS's file layout. Each of those ties is a wall a portable format has to cross.

| Wall | What differs | Example |
| --- | --- | --- |
| CPU instructions | x86-64 and ARM64 speak different machine code | An x64 game does not execute on an Apple silicon CPU without translation |
| Executable format | Windows uses PE, Linux uses ELF, macOS uses Mach-O | The OS loader refuses a file in another format |
| System calls and libraries | Each OS has its own APIs for files, threads, windows and sockets | `CreateWindowEx` exists only on Windows; Cocoa only on macOS |
| Graphics API | Direct3D on Windows and Xbox, Metal on Apple, Vulkan on Linux and Android | A Direct3D 12 renderer has no driver to call on a Mac |
| Platform rules | Code signing, notarization, sandbox and store policies | macOS warns about or blocks unsigned, un-notarized apps |

There are two ways across: **build per platform** (full speed, but a toolchain and testing per target), or **ship
portable code and compile it on each machine** (one build; the platform layer decides what the program can
reach). Translation of another platform's finished build (Rosetta, Wine, Proton, Prism) is a third road that
this plan does not use.

## What ExeWiz 0.5 already has

| Area | Today (0.5.1) | Gap for the goal |
| --- | --- | --- |
| Format | Signed, hashed ZIP; up to six native builds (Windows, Linux, macOS × x64, ARM64) or one portable build; 1 TiB and 200,000 files in format 3 | Enough for large games. Needs a field for per-build requirements (GPU API, minimum OS) |
| Launcher | Verifies, asks once, starts the matching build; per-user install, library, signed updates | Compile the portable build on the machine when no prebuilt build matches; refuse clearly otherwise |
| Portable runtimes | Lua 5.4 and WASI Preview 1, text output only: no window, graphics, input or network | An on-machine Wasm-to-native compiler and the native platform layer: window, input, audio, GPU, files, network by permission |
| Build | `ewiz build`, `quick`, `pack` recipes; a `dotnet` helper; collecting builds made on other machines (`docs/distributed.md`) | One command that compiles every target for each language, cross-compiling where possible |
| SDK | v1: environment variables plus `ewiz sdk` CLI for settings and saves; helper files for C, C++, C#, Go, Java, JS, Lua, Python, Rust | A real library per language with the platform API, identical in both tiers |
| Engines | Godot and Unity export helpers; GitHub Actions workflow template | An Unreal integration; engine exports that produce the `.ewz` directly |

## Architecture: .ewz as a build target

```text
Your project (C, C++, Rust, Go, Zig, Java, Kotlin, C#, Python, Swift, or a Godot/Unity/Unreal project)
        │
    ewiz build ── one command, every target
        │
   ┌────┴─────────────────────────────┐
Prebuilt tier                    Portable tier
each language's compiler,        one WebAssembly build,
once per OS and CPU              compiled to native on each machine
   └────┬─────────────────────────────┘
        │
  One .ewz file (manifest, signature, every build)
        │
ExeWiz on the user's machine:
  1. matching prebuilt build → starts as itself
  2. otherwise compile the portable build to native once, cache it, start it
     linked to the native platform layer (SDL3 + wgpu)
  3. otherwise say which builds exist and which this machine needs
```

Rules the launcher follows, in order:

1. **Prebuilt native build** for this OS and CPU, if the file has one.
2. **The portable build, compiled to native code on this machine.** The first launch compiles it for this CPU and
   caches the result, keyed to the file's hash and the ExeWiz version. Later launches start the cached machine
   code directly.
3. Otherwise, say plainly which builds the file has and which this machine needs. ExeWiz never emulates and never
   guesses.

**How on-machine compilation works.** The portable build is WebAssembly: a typed, CPU-neutral instruction set
designed to be compiled ahead of time. ExeWiz compiles it with an optimizing backend (Cranelift, as Wasmtime uses,
or LLVM, as WAMR's AOT compiler uses). The output is ordinary x64 or ARM64 code. Its calls to the platform API link
straight to ExeWiz's native SDL3 and wgpu code, so a draw call goes from the game to the GPU driver with no
translation step. GPU shaders take the same road they already do in every game: portable SPIR-V or WGSL, compiled
by the driver on the machine.

The manifest gains one field per build: what it needs (GPU API such as Vulkan, Metal or Direct3D 12; minimum OS
version; download size). The launcher can then refuse cleanly instead of crashing.

## The SDK: one platform API, two implementations

The SDK is defined once, as versioned interface files in WebAssembly's interface language (WIT). From that one
definition ExeWiz generates the bindings for each language and builds two implementations:

- **Native library** linked into prebuilt native builds. It wraps proven libraries instead of rewriting them:
  SDL3 for windows, input and audio, wgpu for GPU access on Vulkan, Metal and Direct3D 12.
- **On-machine linking** for portable builds. The same calls are Wasm imports; when ExeWiz compiles the build to
  native code it links them to the same SDL3 and wgpu code, behind a permission check.

A program written against the SDK compiles to either tier unchanged. A native program that never uses the SDK
still works: the SDK is optional in the prebuilt tier and required only for portable graphics.

| Module | Covers | Prebuilt tier | Portable tier |
| --- | --- | --- | --- |
| `app` | Identity, version, launch arguments, data, save and cache folders | Exists today as v1 environment variables | Granted by default |
| `window` | Windows, fullscreen, DPI, clipboard, drag and drop | SDL3 | Granted by default |
| `input` | Keyboard, mouse, touch, gamepads | SDL3 | Granted by default |
| `audio` | Playback, mixing, recording | SDL3 | Playback granted; recording asks |
| `gpu` | WebGPU-shaped API, compute and render | wgpu | Granted by default |
| `files` | The app's own folders; user-chosen files through a picker | OS | App folders granted; anything else through the picker only |
| `net` | HTTP, WebSocket, UDP for multiplayer | OS | Asks, per host |
| `system` | Notifications, open URL, power, locale | OS | Granted, rate-limited |

Languages get generated bindings first (C, C++, Rust, Go, C#, Zig) and hand-written idiomatic wrappers second.
Engines need no SDK: they already have their own platform layer.

## Build pipeline

`ewiz build` reads the project, picks the language adapter, and builds each requested target in the cheapest place
that can build it correctly.

1. **Detect.** Find the language and build system (Cargo.toml, CMakeLists.txt, .csproj, go.mod, an engine
   project). The existing Compatibility Doctor reports what each target needs before anything runs.
2. **Plan targets.** The portable build, plus any prebuilt targets the author asks for.
3. **Build locally where possible.** The host's own target, plus cross-compiles that are reliable from this host
   (Go, Zig, Rust and C/C++ through Zig or clang for Windows and Linux).
4. **Build the rest elsewhere.** A machine of the right OS: the author's own (ExeWiz already collects builds from
   other machines), or a CI runner such as GitHub Actions' macOS runners.
5. **Test each build** without running it (structure, hashes, entry headers), then optionally run a smoke test on
   a machine of that OS.
6. **Pack and sign** into one `.ewz`.

**The macOS problem.** Prebuilt Mac builds need Apple's SDK. Apple's licence for Xcode and its SDKs is generally
read as limiting use to Apple hardware, so cross-compiling Mac apps from Windows or Linux is legally unclear. The
plan treats prebuilt Mac builds as needing a Mac. The portable tier avoids the problem: it needs no Mac build at
all. (The licence term still needs reading in full.)

**Signing.** ExeWiz signs the `.ewz` itself with the author's key today. Signing and notarizing native builds inside
it uses the author's own Apple and Windows certificates; ExeWiz should automate the steps but never hold those keys.

## Security and trust

| | Prebuilt tier | Portable tier |
| --- | --- | --- |
| What the program can do | Anything the user's account can do, like any `.exe` | Only what the platform layer grants: its own folders, the window, picked files; network and microphone by asking |
| What ExeWiz guarantees | The file is intact, unchanged since signing, and its signer is the same key as before | All of that, plus the sandbox limits, which survive compilation to native code |
| First-open prompt | "Runs with full access to your account" | "Runs in ExeWiz's sandbox", with the permissions it asks for |

What stays as it is today: hash and signature checks on every open, approval bound to the exact file, signed updates
only with the same key, and no installer scripts or elevation inside the format. A signature proves the file came
from the same key, not that the author is who they claim.

## Roadmap

No dates yet: each phase needs its own estimate once Phase 1 shows how much work one language takes. Each phase ends
at a gate that must pass before the next starts.

| Phase | Work | Gate |
| --- | --- | --- |
| 1. One command builds every native target | Adapters for Rust, Go, C/C++ (CMake) and .NET; requirements field in the manifest; clear refusal when no build fits; Mac builds on the author's Mac or a CI macOS runner | A Rust and a C++ sample build all four targets from one command |
| 2. Engines export straight to .ewz | Godot and Unity plugins produce the file; a new Unreal plugin; the engine fills in each build's requirements; signing and notarization automated, keys stay with the author | An open-source game ships as one .ewz and runs on Windows, macOS and Linux |
| 3. Platform API and native SDK | WIT definition of app, window, input, audio, gpu, files, net; native library over SDL3 and wgpu; bindings for C, C++, Rust, Go, C# and Zig | One SDK sample game runs natively on all three systems |
| 4. Portable build compiled to native | ExeWiz compiles Wasm to x64 or ARM64 code once, then caches it; permission prompts for network, microphone and user files; the sample game recompiled to Wasm with no source changes | One Wasm build of the sample plays on all six targets |
| 5. More languages | Java and Kotlin, Python, Swift and JavaScript adapters; idiomatic wrappers; order set by which developers ask first | Ongoing, one adapter at a time |

## Risks

| Risk | Why it matters | How the plan handles it |
| --- | --- | --- |
| Speed of AOT-compiled Wasm for big games | Memory bounds checks, indirect-call checks and SIMD limits cost time; browser Wasm measured 45–55% slower | Benchmark a real game workload in Phase 4 with Cranelift, LLVM and wasm2c before promising AAA support; keep the prebuilt tier as the fast path |
| Engines must target it | A GTA-scale game uses an engine (Unreal, in-house) that does not compile to Wasm with a platform API today | Start with engines that already export to Wasm (Godot, Unity web); work with one open-source engine on a full port |
| First-launch compile time | A large game's code can take a long time to compile on a slow machine | Compile in the background during download or install; cache per machine |
| GPU feature gap | wgpu exposes WebGPU-level features; AAA renderers want ray tracing, mesh shaders, bindless resources | Track wgpu and WebGPU extensions; allow a native-only GPU path in the prebuilt tier |
| Mac builds for the prebuilt tier | Apple's SDK licence is read as limiting use to Apple hardware | Mac builds on a Mac or a CI macOS runner; the portable tier avoids the problem |
| Scope | Compiler, platform layer, SDKs and engine plugins are each large | Phases with gates; reuse Wasmtime or WAMR, SDL3 and wgpu instead of writing them |

## Open decisions

- [ ] Is the portable tier the headline of ExeWiz, with prebuilt builds as the fallback, or the other way round
      until Phase 4's benchmarks are in?
- [ ] Compiler backend to evaluate first: Cranelift (via Wasmtime) or LLVM (via WAMR)?
- [ ] Which open-source game or engine is the Phase 2 and Phase 4 test case?
- [ ] Is any paid service (a hosted macOS build machine, code-signing certificates) acceptable, and when? Nothing
      paid is set up without separate approval.
