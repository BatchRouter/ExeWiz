# Portable source and native compiler designs

## Which stage can move between machines?

### Takeaway

Try a dependency-free Dart command first. It offers a documented six-platform SDK matrix and a short route to local machine code. Borrow Swift’s separation of host tools and target SDKs. Keep each app’s original source in EWZ, even when the compiler can export an intermediate form.

### Cited Findings

- **Swift.** [SE-0387](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0387-cross-compilation-destinations.md) describes how an SDK bundle supplies target resources and tool choices to a host compiler. The [Static Linux SDK](https://www.swift.org/documentation/articles/static-linux-getting-started.html) requires a matching open-source toolchain version, even on a Mac with Xcode. It can produce static x86_64 and aarch64 Linux executables. Its musl environment can require source changes in code that imports Glibc. [Windows](https://www.swift.org/install/windows/) lists x86_64 and ARM64 downloads and requires Microsoft tools and a Windows SDK. [macOS](https://www.swift.org/install/macos/) has its own installation path.
- **Dart.** The [SDK matrix source](https://raw.githubusercontent.com/dart-lang/site-www/main/src/content/get-dart/index.md) marks x64 and ARM64 on Windows, Linux and macOS. Check the [OS version limits](https://dart.dev/get-dart) separately. [Dart compilation](https://dart.dev/tools/dart-compile) can emit portable Kernel AST data, a CPU-specific AOT snapshot requiring `dartaotruntime`, or an executable containing compiled application code and a small runtime for garbage collection and type checks. Cross-compilation targets Linux only and can download additional tools. Packages with build hooks need a different build command.
- **Flutter desktop.** [Flutter 3.50](https://docs.flutter.dev/reference/supported-platforms) lists all six desktop combinations and warns of Intel Mac deprecation. [Release builds](https://docs.flutter.dev/resources/architectural-overview) compile Dart to machine code. On [Linux](https://docs.flutter.dev/platform-integration/linux/building), the runnable result includes the executable, shared libraries and data, plus dependencies on system libraries.
- **Nim.** The [compiler guide](https://nim-lang.org/docs/nimc.html#cross-compilation) explicitly warns that generated C depends on the selected OS, CPU and compiler. Its `--compileOnly --genScript` example moves generated C and a build script to the intended target. The [2.4.4 downloads](https://nim-lang.org/install.html) list both requested CPUs on Linux and macOS, with x86 and x86_64 on Windows.
- **Haxe.** [Haxe/C++](https://haxe.org/manual/target-cpp-getting-started.html) generates source, headers and build files. [hxcpp](https://github.com/HaxeFoundation/hxcpp) supplies runtime code and drives the C++ compiler and linker. Its [MSVC configuration](https://github.com/HaxeFoundation/hxcpp/blob/master/toolchain/msvc-toolchain.xml) selects ARM64, but [Haxe 4.3.7 downloads](https://haxe.org/download/) do not explicitly identify a native Windows ARM64 compiler. The separate cppia route requires a script host.
- **Free Pascal.** The [binary catalog](https://www.freepascal.org/) lists x86_64 on all three systems and ARM64 on Linux and macOS. The [compiler FAQ](https://www.freepascal.org/docs/faq/general/) describes cross-compilation, linking runtime units and using Lazarus for desktop applications.

### Inferences

Use the same source archive per app on each host. Generate C or C++ locally and cache it by source digest, compiler, flags, target, SDK and runtime versions. Treat a generated Nim script or hxcpp build file as executable build logic. Keep publisher-supplied scripts out of the first profile. Evaluate Dart Kernel only in a separate experiment that can prove an offline conversion to AOT. A Kernel file falls outside the [source-only study](../../README.md).

### Gaps

As of 21 December 2026, these are upstream capabilities. No ExeWiz run was performed for these candidates. A missing download listing leaves the native host compiler unverified, particularly for Windows ARM64. A target selection flag alone cannot establish that the frontend, build helpers and resulting process ran without translation.

## What must be provisioned or redistributed?

### Takeaway

Track compiler distribution separately from the libraries each generated app uses. For the first experiment, provision tools outside EWZ and record which runtime files remain necessary after the build.

### Cited Findings

- [Swift’s Apache 2.0 runtime exception](https://github.com/swiftlang/swift/blob/main/LICENSE.txt) covers specified attribution requirements for software embedded during compilation. [Windows developers report](https://forums.swift.org/t/what-is-needed-for-consumers-to-use-my-swift-written-dll-i-put-on-nuget/87411) that installed Swift DLLs can hide runtime dependencies. [Microsoft](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) separately restricts Visual C++ redistribution to licensed users and specified files.
- [Dart](https://github.com/dart-lang/sdk/blob/main/LICENSE) and [Flutter](https://github.com/flutter/flutter/blob/master/LICENSE) require the copyright, terms and disclaimer with binary redistributions. [Nim’s MIT terms](https://github.com/nim-lang/Nim/blob/devel/copying.txt) require notices in copies or substantial portions.
- [Haxe](https://haxe.org/foundation/open-source.html) separates a GPLv2+ compiler from an MIT-style standard library. [hxcpp](https://github.com/HaxeFoundation/hxcpp/blob/master/LICENSE.txt) requires notice retention for source redistribution and flags individual file terms. [Free Pascal’s compiler](https://www.freepascal.org/docs/faq/general/) is GPLv2+. Its [runtime exception](https://github.com/fpc/FPCSource/blob/main/rtl/COPYING.FPC) permits linking independent modules and distributing the executable under chosen terms subject to each module’s license.

### Inferences

Inventory the actual toolchain, linked code, dynamically loaded libraries, plugins and data. For an ExeWiz-supplied compiler pack, retain license texts and meet applicable source distribution obligations. Start with vendor-installed platform SDKs.

### Gaps

No redistribution review covered a specific pack, Apple SDK, modified library or plugin set. Resolve rights per pinned artifact before publication.

## How can a standalone package prove native execution?

### Takeaway

Run an independently authored command directly and through a proposed EWZ adapter. Verify the process that computes the answer and retain the generated files for inspection.

### Cited Findings

- The [Go probe](../../reports/Native%20execution%20for%20ExeWiz.md) checked package identity, headers and output. [Qualification rows B01–B11](../../reports/EWZ%20platform%20qualification.md) add offline provisioning, dependency, runtime and failure checks. The [existing lab](../../reports/Testing%20native%20EWZ%20applications.md) recognizes fixed reference archives.

### Inferences

1. Build one archive per implementation containing a manifest and one source file. Reject binaries, snapshots, Wasm, hooks and extra members. Send identical bytes to six clean native hosts. With provisioned tools, an empty app cache and networking blocked, use fixed adapter commands such as `dart compile exe main.dart -o probe`, `swiftc main.swift -o probe`, `nim c main.nim`, `haxe -main Main -cpp out` or `fpc main.pas`. Use platform output names and private build directories.
2. Feed fresh signed 16-bit samples on stdin. Require little-endian half-gain bytes with truncation toward zero, including −3 → −1 and −32768 → −16384. Require exit 2 and empty stdout for odd byte counts. Compare both builds to an independent oracle. Change the divisor in a second reviewed source archive and require a cache miss and changed answers.
3. Record the compiler and child process tree, PE/ELF/Mach-O CPU and selected slice, loaded modules and translation evidence using [Windows process information](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2), [Apple’s translation check](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment) and [Linux binary handlers](https://docs.kernel.org/admin-guide/binfmt-misc.html). Repeat launch without developer paths, with only declared runtime dependencies. Report native AOT with runtime, build-only, missing dependency or uncertain translation separately. Reject fallback to an interpreter, JIT, web view or emulator.

### Gaps

These commands are proposed controls. Desktop qualification still needs a separate local release build, evidence that the app’s compiled code performs the work, and device checks. A running Flutter window alone cannot establish those results.
