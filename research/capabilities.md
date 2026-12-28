# Everything an exe can do, natively on every machine

Of 20 things a native program can do, 17 have a path to running natively from one portable build. 1 works in
ExeWiz today, 11 have a standard or a library and need ExeWiz to build them, and 5 need research first. The other
3 can never be portable (kernel drivers, OS-only APIs, hand-written assembly). For those the file carries a small
native piece per OS beside the portable build, as the last section describes.

In every row the portable build is compiled to the machine's own code by ExeWiz on first launch. "Portable" never
means emulated or interpreted.

## Capabilities

| Capability | What a native exe does | How the portable build does it, natively | Status |
| --- | --- | --- | --- |
| Command-line programs | Reads input, prints output | Lua 5.4 and WASI Preview 1 commands run in ExeWiz 0.5 | Ready today |
| More than 4 GiB of memory | 64-bit pointers | memory64, part of the [Wasm 3.0](https://webassembly.org/news/2025-09-17-wasm-3.0/) standard; the compiler must support it | Needs ExeWiz work |
| SIMD | SSE, AVX, NEON instructions | 128-bit SIMD and relaxed SIMD (Wasm 3.0) compile to SSE or NEON. Wider vectors (AVX2, AVX-512) only exist as the [flexible-vectors](https://github.com/WebAssembly/flexible-vectors) prototype | Needs ExeWiz work |
| Exceptions and tail calls | C++ `throw`, unwinding; functional languages | Exception handling and tail calls, both in Wasm 3.0 | Needs ExeWiz work |
| Garbage-collected languages | Java, Kotlin, C#, Dart ship their own runtime | Wasm GC (Wasm 3.0): the compiler emits managed objects; ExeWiz's compiled code collects them, so no runtime ships in the file | Needs ExeWiz work |
| Plugins, mods, dynamic libraries | Loads `.dll`, `.so`, `.dylib` at run time | Separate Wasm components linked through the [component model](https://github.com/WebAssembly/component-model) and WIT interfaces; each mod gets its own sandbox | Needs ExeWiz work |
| Files | Reads and writes anywhere the account can | The app's own folders by default; anything else through a picker the user drives | Needs ExeWiz work |
| Networking | TCP, UDP, DNS | [wasi:sockets](https://github.com/WebAssembly/wasi-sockets) (TCP, UDP, name lookup), behind a per-host permission | Needs ExeWiz work |
| Windows, input, audio | Win32, Cocoa, X11 or Wayland, often through SDL | ExeWiz platform API, implemented with SDL3 and linked in at compile time | Needs ExeWiz work |
| GPU rendering and compute | Direct3D, Metal, Vulkan | WebGPU-shaped API through wgpu, which drives Vulkan, Metal or Direct3D 12 natively | Needs ExeWiz work |
| Starting other programs | `CreateProcess`, `fork`/`exec` | A permissioned platform call; opening another `.ewz` goes through ExeWiz's normal review | Needs ExeWiz work |
| Debugging and profiling | Native debuggers, profilers | Debug info carried in the build; Wasmtime already lets [gdb and lldb](https://docs.wasmtime.dev/examples-debugging-native-debugger.html) debug compiled Wasm | Needs ExeWiz work |
| Full native speed | Machine code tuned for one CPU | Optimizing AOT compile on the machine; about 1.3–2.4× native today depending on the compiler ([findings](findings.md)); must be measured on game workloads | Needs research |
| Threads | OS threads sharing memory | Shared memory and atomics are at phase 4, and Wasmtime supports them with known issues; creating threads is a [draft](https://github.com/WebAssembly/shared-everything-threads); the component model's 0.3 line adds cooperative threads. ExeWiz could offer a thread-spawn platform call meanwhile | Needs research |
| JIT inside the app | JavaScript engines, emulators and scripting languages write machine code at run time | The app cannot write machine code. It emits new Wasm and asks a platform call to compile and link it natively, the way browsers load new modules | Needs research |
| Advanced GPU features | Ray tracing, mesh shaders, bindless resources | Beyond WebGPU today; needs wgpu extensions or a defined extension mechanism in the platform API | Needs research |
| Hardware devices | USB, serial, MIDI, VR headsets | Gamepads come with SDL3. Others need permissioned device APIs, designed one class at a time | Needs research |
| OS-only APIs | Registry, COM, Cocoa services, shell extensions | No portable equivalent: a native piece per OS (escape hatch) | Native-only |
| Hand-written assembly and CPU intrinsics | Code for one instruction set | Rewrite with portable SIMD, or ship it as a native piece per CPU | Native-only |
| Kernel drivers, kernel anti-cheat, system services | Runs inside or beside the OS kernel | Cannot be portable by nature; stays a native, separately installed component | Native-only |

## Escape hatches: native pieces beside the portable build

A program that needs one of the native-only features keeps its portable core and adds a small **native piece**
for each OS that needs it. The file stays one file.

1. The author declares the piece in the manifest: its interface (a WIT file), which targets it exists for, and
   why it needs full access.
2. `ewiz build` compiles each piece with that OS's own toolchain, as in the prebuilt tier, and packs it beside the
   portable build.
3. On launch, ExeWiz compiles the portable core to native code and links its calls to the piece for this machine.
   Both run as native code in one process.
4. A machine with no piece for its OS still runs the portable core; the program asks the platform API whether the
   piece is present and works without it.
5. A file with any native piece shows the full-access first-open prompt, since that piece can do anything the
   account can.

This keeps hard cases (a Windows shell extension, a macOS menu-bar service, a tuned AVX-512 kernel) from forcing
the whole program back into six separate builds.

### Open questions

- Can one process safely hold sandboxed portable code and a full-access native piece, or does the piece need its
  own process?
- How does a JIT-heavy runtime (a JavaScript engine, an emulator) perform when every new code block goes through
  the platform compile call?
- What is the minimum thread support the platform API must provide before shared-everything-threads is standard?
