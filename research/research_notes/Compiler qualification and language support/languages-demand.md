# Which application developers should ExeWiz serve first?

## What does usage tell us about demand?

### Takeaway

First let developers bring an unfamiliar command, desktop application or game written in one of the languages already in the lab. For new languages, prioritize Dart for application developers, Swift for Mac developers, Fortran for scientific libraries and Zig for native tools. Give Python and TypeScript a separate feasibility study early because many developers use them.

### Cited Findings

- In [Stack Overflow’s 2026 language survey](https://survey.stackoverflow.co/2026/technology/data/languages), 14,099 people answered a multiple-selection question about extensive work in the previous year. JavaScript reached 62.0%, Python 58.0%, TypeScript 43.8%, Java 27.6%, C# 27.1%, C++ 24.3%, C 21.8%, Rust 18.0% and Go 16.5%. SQL (58.4%) and shell languages (51.3%) show how often developers work with more than application source. The [survey methodology](https://survey.stackoverflow.co/2026/methodology) describes inclusion rules.
- [GitHub’s 2026 Octoverse](https://github.blog/news-insights/octoverse/octoverse-commits-pushes-reach-new-highs-in-2026-as-developers-build-with-agents/) ranks TypeScript, Python and JavaScript first through third by contributors. [JetBrains’ 2026 language index](https://devecosystem.jetbrains.com/tools-and-trends) also reports sustained growth in TypeScript, Python and Rust. A contributor, a survey respondent and an installed application are different units.
- Among [GDC’s November 2026 respondents](https://gdconf.com/state-of-the-game-industry-november-2026/), 81% were targeting PC for their upcoming game. Developers reported using Unreal (35%), Unity (28%) and proprietary engines (23%). Engine usage describes a build and asset workflow. [Unity IL2CPP](https://docs.unity3d.com/6000.0/Documentation/Manual/il2cpp-introduction.html) generates C++ and compiles it with runtime components. [Godot](https://docs.godotengine.org/en/stable/getting_started/step_by_step/scripting_languages.html) offers GDScript and C# plus C and C++ through GDExtension.
- Actual projects illustrate different requirements. [GitHub CLI](https://github.com/cli/cli/blob/trunk/go.mod) has a Go module graph. [ripgrep](https://github.com/BurntSushi/ripgrep#building) uses Rust and Cargo. [KeePassXC’s build guide](https://github.com/keepassxreboot/keepassxc/wiki/Building-KeePassXC) requires a Qt toolchain. [SciPy](https://docs.scipy.org/doc/scipy/building/index.html) needs compatible C, C++ and Fortran tools plus numerical libraries. None of these projects was qualified here.

### Inferences

Rank an addition by the useful applications it would admit, how many intended recipients can build it locally, and what the existing SDK can cover. Ask developers for source they can redistribute, a lockfile, required libraries, supported systems and one observable task. Count distinct projects and record the first blocker for each. Ten requests for a missing Qt plugin call for different work from ten requests for a new compiler.

### Gaps

These surveys include web and server work, GitHub measures activity on one service, and GDC samples game professionals. The percentages overlap. They cannot establish a proportion of desktop apps covered or willingness to distribute source. A proprietary engine, paid plugin or private dependency could rule out a project even with a working compiler. No representative sample of ExeWiz publishers was available for this assessment.

## Which language and framework profiles merit investment?

### Takeaway

Publish the source dialect, compiler and mode, permitted libraries and framework, host OS and processor for each supported profile. For example, “C++17 with Qt Widgets on Windows 11 ARM64” makes a testable promise. The priorities below are proposals as of 21 December 2026.

### Cited Findings

- The [six-host report](../../reports/Testing%20native%20EWZ%20applications.md) records 34 native Tally passes. Go, Rust, C, C++ and C# Native AOT passed on six hosts each. Java Native Image passed on four. The pinned Java toolchain was unavailable for Windows ARM64 and Intel macOS. JavaScript and Python contributed 12 runtime results. The [lab](../../../sdk/conformance/README.md) accepts exact reference archives and shares a Rust window. The [independent Go PNGInfo command](../../native/pnginfo/README.md) was exercised on Linux x64.
- [Qt 6.12](https://doc.qt.io/qt-6/supported-platforms.html) lists particular OS, compiler and processor combinations, including MSVC on Windows ARM64. [Avalonia](https://docs.avaloniaui.net/docs/deployment/native-aot) documents Native AOT deployment. [WPF](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/overview/) runs only on Windows. [.NET Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) restricts dynamic loading and runtime code generation. [GraalVM](https://www.graalvm.org/jdk25/reference-manual/native-image/metadata/) needs reachability information for dynamic behavior such as reflection.
- [Dart’s executable compiler](https://dart.dev/tools/dart-compile#exe) produces machine code with runtime services. [Flutter](https://docs.flutter.dev/reference/supported-platforms) lists desktop deployment targets and is phasing out Intel Macs. [Swift](https://www.swift.org/platform-support/) lists Windows, Linux distributions and macOS. [Kotlin/Native](https://kotlinlang.org/docs/native-target-support.html) illustrates why the build host matters. Linux ARM64 is a target but cannot host final compilation. Kotlin 2.5.0 also drops the Intel Mac host.
- [TypeScript](https://www.typescriptlang.org/) ordinarily becomes JavaScript. [Electron](https://www.electronjs.org/docs/latest/) embeds Chromium and Node. [CPython extensions](https://docs.python.org/3/extending/extending.html) can contain native C++ while the surrounding app still runs through Python. [Free Pascal’s Delphi mode](https://www.freepascal.org/docs-html/prog/progse74.html) aims at dialect compatibility, leaving framework compatibility to be tested separately.

### Inferences

| Priority | Candidate source | First useful scope and reason to limit it |
| --- | --- | --- |
| 1. Qualify existing native routes | Go with cgo off, Rust with a pinned edition, C17, C++17 | Start with offline commands, then multiple source files and pinned libraries. Separate cgo, Cargo build scripts and procedural macros, C++20/23, C23, GNU/MS extensions, Objective-C++ bridges and per-CPU assembly. Each changes the tools, executable build steps or ABI. |
| 1. Add desktop and game capabilities | C or C++ with SDL3, C++ with Qt Widgets, Rust with egui or a native window library, C# Native AOT with Avalonia | Test one framework per app. Add GTK 4, wxWidgets, Qt Quick/QML, Win32, WinUI, WPF, WinForms and AppKit only under named host and execution profiles. Audit QML script execution. A Rust host painting every window cannot qualify these bindings. |
| 1. Grow enterprise coverage | C# with .NET Native AOT, Java with GraalVM Native Image | Start with file import and a database transaction. Add trimming, resources, reflection, JNI and generated proxies explicitly. Evaluate JavaFX, Swing, Spring and other libraries independently. Retain the two Java gaps until a replacement has passed. |
| 2. Add application languages | Dart, then Flutter as its own engine and plugin test. Swift with Foundation, then SwiftUI/AppKit on Mac. Objective-C and Objective-C++ for existing Apple code | Dart offers a path from CLI to GUI. Swift reaches Mac-specific projects and mixed native libraries. Verify the actual local SDK, plugin build, licensing and OS minimum before adding each target. |
| 2. Extend native libraries | Modern Fortran with ISO_C_BINDING, then fixed-form Fortran 77. Zig with a pinned language version | Fortran brings numerical kernels into C, Rust and other apps without porting the math. Zig offers a small native utility and C interop trial. Require a real project before adding further systems languages such as D, Nim, Odin, Crystal, V or Ada/SPARK. |
| 2. Study high-demand gaps early | Python 3, JavaScript ECMAScript modules and CommonJS, TypeScript, JSX/TSX | Collect a CLI, scientific extension and desktop app. A restricted compiler must document rejected imports, dynamic calls and missing APIs. Check CPython, NumPy, Node, browser DOM, React, Electron and Tauri dependencies individually. Decline incompatible apps under the native contract. |
| 3. Extend managed and functional ecosystems on request | Kotlin/Native, Kotlin/JVM, Scala Native, Scala/JVM, Groovy, Clojure, F#, VB.NET, Haskell, OCaml, Common Lisp and Scheme | Try one existing project with its real libraries. Distinguish native compiler backends from JVM, CLR or other runtime execution. Compiler sharing gives no automatic credit for serializers, reflection, coroutines or UI libraries. |
| 3. Require a specialist sponsor | Object Pascal/Free Pascal, Lazarus LCL, Delphi VCL/FireMonkey, GnuCOBOL and vendor COBOL, VB6, VBA, RPG, PL/I | Start with a batch converter where the vendor dialect, record format and expected output are known. Check database, Office, COM, mainframe services, licensed components and 32-bit dependencies before committing. Keep VBA, VB6 and VB.NET separate. |
| 3. Defer general runtime and engine ecosystems | Lua 5.4, LuaJIT, Luau, GDScript, Ruby, PHP, Perl, Tcl/Tk, R, Julia, MATLAB/Octave, Erlang, Elixir, POSIX sh, Bash, PowerShell and Windows batch | Ask what executes the app after the build. An interpreter, VM, interactive runtime or external command chain needs a separate scope. Unreal C++/Blueprints, Unity C#/IL2CPP, Godot and LÖVE need engine-specific proof, including source rights, plugins and asset import. |

Treat SQL dialects, HTML/CSS, XAML, declarative resources and shader source as declared inputs with their own consumers. Test SQLite SQL separately from a remote database. Give GLSL, HLSL, Metal shading language and WGSL their own graphics tests. Treat CUDA and HIP kernels as optional hardware-specific workloads. PE, ELF and Mach-O identify output formats. LLVM, compiler drivers and build systems belong in the toolchain record.

### Gaps

The order within tier 2 depends on the first independent projects. No compiler or framework gains six-host support from a vendor target list. The [released package routes](../../../README.md#what-runs-where) remain separate. For this proposal the EWZ carries source, declarative metadata and permitted data assets. Exclude bundled executables, precompiled app libraries, bytecode payloads, WebAssembly and emulation. Verify host-provided tools and libraries independently. Refuse an unavailable native profile without falling back to another execution mode.

## Which applications would establish useful coverage?

### Takeaway

Build each independent app directly and through ExeWiz from identical source and pinned dependencies. Give each host the same EWZ bytes, an empty app cache, approved local tools and no network during compilation. Compare both runs against an independently specified answer.

### Cited Findings

The [qualification catalog](../../reports/EWZ%20platform%20qualification.md) distinguishes language, host, window, device and permission evidence. The [native execution study](../../reports/Native%20execution%20for%20ExeWiz.md) identifies first-build isolation, local executable trust and cache integrity as separate release concerns.

### Inferences

| Workload | Minimum independent demonstration |
| --- | --- |
| CLI and TUI | Search a tree containing Unicode names, spaces and binary files. Compare matches, diagnostics and exit codes for a hit, miss and bad pattern. Interrupt a pipe and resize a terminal. Verify restoration. |
| Desktop GUI | Open a document by double-click, compose non-Latin text, undo, tab through controls, verify screen-reader names, move across DPI settings, cancel a save, then save and reopen offline. |
| Game | Run an original, fixed-seed scene for 600 simulation ticks. Match its end state. Compile shader source locally, check selected pixels and stereo samples, then exercise controller reconnect, audio loss and suspend on hardware. |
| Enterprise | Import synthetic invoices under two locales. Check exact decimal totals, timezone conversions and duplicate-key rollback. Remove a required resource or reflection registration and verify a useful failure. |
| Scientific | Call Fortran through C with a non-square, strided array. Check shape, indexing, numeric tolerance, NaNs and an error result. Test optional BLAS separately. Compare the same job with and without threading. |
| Legacy | Convert synthetic fixed-width records containing signed packed decimals and a named EBCDIC code page. Verify exact bytes, rejected short records and safe restart after interruption. |

### Gaps

Start with Windows, Linux and macOS on x64 and ARM64, recording OS versions, Linux distribution and libc, native compiler host, SDK, hardware and actual child architecture. Qualify headless Linux, musl, FreeBSD or Linux RISC-V as individual additions. Check installer, trust, permissions, display and device assumptions anew. Mobile distribution needs a separate design review given [Apple App Review guideline 2.5.2](https://developer.apple.com/app-store/review/guidelines/#software-requirements) and [Google Play’s executable-code rules](https://support.google.com/googleplay/android-developer/answer/9888379?hl=en). Neither policy alone establishes whether a specific source compiler design would be accepted. Leave consoles, browsers, embedded boards and other operating systems unclaimed.
