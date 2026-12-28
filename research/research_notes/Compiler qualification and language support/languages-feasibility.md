# Which languages can ExeWiz build locally?

## Which desktop profiles deserve priority?

### Takeaway

As of 21 December 2026, qualify pure Go first. Keep Rust, C, C++ and C# Native AOT in the six-host test set. Try Zig next among missing languages because its project publishes all six compiler builds. Keep Java Native Image limited to the four hosts demonstrated with the selected JDK. These are engineering priorities, not release claims.

### Cited findings

The [six-host Tally run](../../reports/Testing%20native%20EWZ%20applications.md#results-from-the-expanded-run) recorded 34 native builds and 12 runtime passes. The [lab](../../../sdk/conformance/README.md) accepts fixed fixtures. The [independent Go PNGInfo trial](../../native/pnginfo/README.md) used an existing toolchain on Linux x64 and a separate developer command. The [released launcher](../../../README.md#what-runs-where) has different package modes.

In each OS column, read **x64 / ARM64**. **Pass** means a native Tally result only. **Host** means a published toolchain, package or explicit native development route warrants a trial. **Target** means the backend or platform is listed, but a qualifying local compiler remains unproven. **Blocked** means a known gap for the named distribution or version. **?** means insufficient evidence. **VM** marks observed runtime compatibility, excluded from native totals. A listed host alone proves neither an offline build nor absence of translation.

| Language and adapter | Windows | Linux | macOS | Evidence and scope |
|---|---|---|---|---|
| Go, pure standard library | Pass / Pass | Pass / Pass | Pass / Pass | [Go 1.27.0 probe](../../reports/Native%20execution%20for%20ExeWiz.md), cgo off. |
| Rust, rustc + std | Pass / Pass | Pass / Pass | Pass / Pass | [Run](../../reports/Testing%20native%20EWZ%20applications.md), [Intel macOS now Tier 2](https://doc.rust-lang.org/rustc/platform-support/apple-darwin.html). |
| C17 and C++17, separate adapters | Pass / Pass | Pass / Pass | Pass / Pass | Both passed each [host job](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730). Pin compiler, linker, CRT and C++ library separately. |
| C#, .NET 10 Native AOT | Pass / Pass | Pass / Pass | Pass / Pass | [Workflow](../../../.github/workflows/native-source.yml), [AOT prerequisites and limits](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/). |
| Java, GraalVM Community JDK 25 Native Image | Pass / Blocked | Pass / Pass | Blocked / Pass | [Pinned distribution](../../../.github/workflows/native-source.yml). Require [reflection and resource metadata](https://www.graalvm.org/jdk25/reference-manual/native-image/metadata/). |
| JS via Node and Python via CPython | VM / VM | VM / VM | VM / VM | [Both ran on each machine](../../../sdk/conformance/README.md). |
| Zig, zig build-exe | Host / Host | Host / Host | Host / Host | [Signed archives for all six](https://ziglang.org/download/). Begin with one file and no build script. |
| Swift, swiftc | Host / Host | Host / Host | ? / Host | [Windows downloads](https://www.swift.org/install/windows/), [Linux installers](https://www.swift.org/install/linux/), [macOS tools](https://www.swift.org/install/macos/). Verify the Intel slice of a pinned toolchain. |
| Nim, C backend | Host / ? | Host / Host | Host / Host | [Nim 2.4.4 downloads](https://nim-lang.org/install.html), [backend options](https://nim-lang.org/docs/nimc.html). Require a native C toolchain too. |
| Haskell, GHC | Host / ? | Host / Host | Host / Host | [GHC 9.12.2 binary distributions](https://www.haskell.org/ghc/download_ghc_9_12_2.html). Recheck the maintained version before pinning. |
| Free Pascal, fpc | Host / ? | Host / Host | Host / Host | [Compiler downloads by processor](https://www.freepascal.org/docs/download/). Test the selected dialect separately. |
| OCaml, ocamlopt | Target / ? | Target / Target | Target / Target | [Native backend table](https://github.com/ocaml/ocaml/blob/trunk/README.adoc), [Windows compiler choices](https://ocaml.org/docs/ocaml-on-windows). Confirm the complete installed switch. |
| Kotlin/Native 2.5 | Host / ? | Host / Target | Blocked / Host | [Host and target tables](https://kotlinlang.org/docs/native-target-support.html). Windows x64 target is Tier 3. Linux ARM64 can receive output but cannot host the final build. Intel Mac host support ended in 2.5. |
| Crystal, LLVM | Target / Target | Host / Target | Target / Target | [Platform table](https://crystal-lang.org/reference/1.21/syntax_and_semantics/platform_support.html), [Debian x64 package](https://packages.debian.org/trixie/crystal). Check host archives separately, especially Windows ARM64. |
| Fortran, gfortran | Host / ? | Host / Host | ? / Host | [Windows installation](https://fortran-lang.org/learn/os_setup/install_gfortran/), [UCRT64 vs CLANGARM64](https://www.msys2.org/docs/environments/), [Debian](https://packages.debian.org/trixie/gfortran), [Homebrew](https://formulae.brew.sh/formula/gcc). Use native tools only. |
| D via LDC, Ada via GNAT, COBOL via GnuCOBOL, Vala via valac, Common Lisp via SBCL | ? / ? | Host / Host | ? / ? | Debian provides both architectures for [LDC](https://packages.debian.org/trixie/ldc), [GNAT](https://packages.debian.org/trixie/gnat-14), [GnuCOBOL](https://packages.debian.org/trixie/gnucobol3), [Vala](https://packages.debian.org/trixie/valac) and [SBCL](https://packages.debian.org/trixie/sbcl). Five separate pilots. These entries cover Debian only. |

### Inferences

1. **First qualification.** Reuse the independent Go route, then introduce single-file Rust, C17, C++17 and C# separately. For each, allow a fixed SDK and reviewed standard-library surface. Keep Cargo build scripts, procedural macros, compiler plugins, NuGet targets, source generators supplied by the app and downloaded dependencies outside the initial profile.
2. **Next trials.** Start Zig and Swift CLI. Try Dart CLI via [dart compile exe](https://dart.dev/tools/dart-compile), which produces machine code plus a small runtime. Verify every [SDK host architecture](https://dart.dev/get-dart) independently. Test F# and strict VB on the six [.NET AOT targets](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) with separate generated projects. Verify [F# formatting](https://learn.microsoft.com/en-us/dotnet/fsharp/whats-new/fsharp-11) against the chosen version and reject [VB late binding](https://learn.microsoft.com/en-us/dotnet/api/microsoft.visualbasic.compilerservices.newlatebinding.lateget?view=net-10.0). Give [Scala Native with Clang](https://www.scala-native.org/en/stable/user/setup.html), Kotlin/Native and JVM frontends through Native Image distinct profiles. C# and Java results cannot establish their behavior.
3. **Specialist pilots.** Pick the verified host pairs above and a workload exposing each adapter's costs. Test Fortran array order and numerical tolerances before adding BLAS, OpenMP or a separate Flang adapter. Check GNAT tasking and exceptions, [GnuCOBOL's generated C and libcob](https://gnucobol.sourceforge.io/further-information.html) with decimal fields and indexed records, and Pascal string encodings. Keep Delphi separate because [RAD Studio's documented development environment](https://docwiki.embarcadero.com/RADStudio/Florence/en/Installation_Notes) requires Windows. Add Vala/GObject, Qt, Lazarus, SwiftUI or Flutter as individual UI qualifications. [Flutter's deployment matrix](https://docs.flutter.dev/reference/supported-platforms) does not establish a local Flutter build or widget accessibility.
4. **Runtime or restricted subset.** Classify by what runs application logic. A linked GC, scheduler or allocation runtime can accompany machine code, as in [Native Image](https://www.graalvm.org/jdk25/reference-manual/native-image/). A [Node single executable](https://nodejs.org/api/single-executable-applications.html), TypeScript emitted to JS or [embedded CPython](https://docs.python.org/3/extending/embedding.html) still needs a script engine. Require a separately named reduced language and tests rejecting unsupported imports, dynamic evaluation and interpreter callbacks before counting a Python-like or JS-like AOT route. Inspect [SBCL saved images](https://www.sbcl.org/manual/) and [Julia AOT](https://docs.julialang.org/en/v1/devdocs/aot/) for runtime compilation on previously unseen inputs before admission.

### Gaps

No new builds were run for these notes. Host availability varies by version. The matrix deliberately leaves unverified cells open, including alternative Java distributions. Keep versioned Intel Mac hardware in CI or retire affected claims explicitly. A compiler running through Rosetta, Windows translation or QEMU cannot fill a native cell.

## What qualifies as complete, and where does desktop support stop?

### Takeaway

Define completion for a published profile and target list. A six-host desktop claim needs the same app archive to pass on every listed host. New OS families and firmware need their own launch models.

### Cited findings

- The [qualification catalog](../../reports/EWZ%20platform%20qualification.md) distinguishes language, host, window and device evidence, including independent builds, offline bootstrap and ABI checks. [Microsoft's redistribution list](https://learn.microsoft.com/en-us/visualstudio/releases/2022/redistribution), [Apple's agreements](https://developer.apple.com/support/terms/) and [Qt's LGPL obligations](https://www.qt.io/development/open-source-lgpl-obligations) cover separate components and rights.
- [FreeBSD](https://www.freebsd.org/platforms/) lists amd64 and aarch64 as Tier 1. [Rust](https://doc.rust-lang.org/rustc/platform-support.html) also lists RISC-V Linux host tools. [OCaml](https://github.com/ocaml/ocaml/blob/trunk/README.adoc) lists Linux native backends for RISC-V, Power and IBM Z.
- Apple requires [code signing](https://support.apple.com/guide/security/app-code-signing-process-sec7c917bf14/web). [App Review rule 2.5.2](https://developer.apple.com/app-store/review/guidelines/) restricts functionality-changing code and provides a narrow education exception. Android's [NDK ABI list](https://developer.android.com/ndk/guides/abis) describes output. [Android 10 restrictions](https://developer.android.com/about/versions/10/behavior-changes-10) prevent untrusted apps targeting API 29+ from executing files directly in their home directory. [Google Play](https://support.google.com/googleplay/android-developer/answer/16559646) separately restricts executable downloads.
- [Arduino](https://docs.arduino.cc/arduino-cli/sketch-build-process/) builds for a board. [MicroPython](https://micropython.org/) targets constrained devices and implements a subset of Python's standard library.

### Inferences

- Publish a support record per language version, compiler backend and digest, SDK, dependency policy, OS version, CPU, ABI, libc and capability set. Require native compiler, linker and child process verification, clean offline provisioning, an independently authored app, direct-build parity, unsupported-feature rejection, cache invalidation, diagnostics and every applicable device, trust, update and removal check. Keep unavailable, untested and failed cells visible. Never fall back to another execution mode.
- Provision tools independently of the EWZ. Keep a license inventory for compiler, headers, SDK, runtime and linked libraries. Use vendor installation where redistribution rights remain unclear. Assign a maintainer and retest every version change. Share tooling and fixtures across adapters, while retaining per-language answers and exclusions.
- Pilot FreeBSD amd64 then aarch64 separately. Give OpenBSD, NetBSD and Linux musl their own launch, graphics, library and installer tests. Try Linux riscv64 before ppc64le, s390x or 32-bit ARM, subject to physical hardware and maintainers. Test endianness, data widths, alignment and CPU baseline explicitly.
- Exclude general local execution on iOS/iPadOS and Android from the desktop promise. Assess signed, platform-specific app export separately if requested. A Play restriction on executable downloads alone does not settle every source-compilation scenario. Keep embedded C/C++, Rust, Zig, Ada and Arduino firmware under board-specific cross-build and hardware testing. A successful flash provides no desktop evidence.

### Gaps

A distribution-rights review, clean-machine tests and native hardware measurements are outstanding for proposed profiles. No store approval, firmware execution or broader desktop support is implied.
