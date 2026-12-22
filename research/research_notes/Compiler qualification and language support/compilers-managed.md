# Managed languages compiled to native code

## Which compilers can build on the recipient’s machine?

### Takeaway

Qualify a small C# command first. It is the only managed profile with [Tally results on all six hosts](../../reports/Testing%20native%20EWZ%20applications.md). Try Java on Intel Mac with BellSoft next. For Scala, test the independent Scala Native backend on Windows ARM64 first.

### Cited Findings

Evidence as of 21 December 2026. Each cell describes a native build on that host. **Ran** means the existing Tally experiment passed. **Listed** means upstream names the platform. A dash means no matching host in that distribution’s cited list. No new builds were run for this note.

| Distribution | Windows x64 | Windows ARM64 | Linux x64 | Linux ARM64 | Mac Intel | Mac ARM64 |
| --- | --- | --- | --- | --- | --- | --- |
| [C# Native AOT, .NET 10.0.x](../../reports/Testing%20native%20EWZ%20applications.md) | Ran | Ran | Ran | Ran | Ran | Ran |
| [GraalVM Community 25.6.5.1](https://github.com/graalvm/graalvm-ce-builds/releases/tag/graal-25.6.5.1), [Java Tally](../../reports/Testing%20native%20EWZ%20applications.md) | Ran | — | Ran | Ran | — | Ran |
| [Liberica NIK 25.0.5.1-1](https://docs.bell-sw.com/liberica-nik/latest/general/release-notes/) | Listed | — | Listed | Listed | Listed | Listed |
| [Kotlin/Native 2.5.0](https://kotlinlang.org/docs/whatsnew25.html), [host and target tiers](https://kotlinlang.org/docs/native-target-support.html) | Tier 3 | — | Tier 2 | Target only | — | Tier 1 |

- The [workflow](../../../.github/workflows/native-source.yml) skipped Java on two machines. The pinned release lacked those downloads, so compilation never started. [GraalVM 25](https://www.graalvm.org/release-notes/JDK_25/) last covered Intel Mac in 25.0.1. BellSoft lists a newer Intel build under its own versioning.
- [.NET 8 and 9+ Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) list all six architectures. The [.NET 10 OS table](https://github.com/dotnet/core/blob/main/release-notes/10.0/supported-os.md) lists macOS 15, 26 and 27. The [launcher’s macOS 13 minimum](../../../README.md) cannot establish SDK support on 13 or 14.
- [Kotlin/Native 2.5.0](https://kotlinlang.org/docs/whatsnew25.html) errors on the Intel Mac target deprecated in 2.3.20 and drops that compiler host. [Linux ARM64 is a Tier 2 target](https://kotlinlang.org/docs/native-target-support.html) without a listed compiler host. Cross-compiling elsewhere fails the local-build requirement.
- [Scala Native 0.5.13](https://scala-native.org/en/latest/changelog/0.5.x/0.5.13.html) added Windows ARM64. Its [toolchain](https://scala-native.org/en/latest/user/setup.html) uses LLVM/Clang. Its [Java library](https://scala-native.org/en/latest/lib/javalib.html) implements a subset of JDK APIs in Scala.

### Inferences

Prioritize a real ARM64 Windows Scala build with a native JDK, ARM64 MSVC tools and Clang reporting `aarch64-pc-windows-msvc`. If it passes, repeat on the other five hosts. Do not treat Scala Native as a replacement backend for arbitrary JVM dependencies. Give Kotlin/JVM and Scala/JVM their own Native Image rows even when they use the same JDK.

### Gaps

No six-host results here for F#, VB, Kotlin or Scala. No tested Windows ARM64 Native Image distribution. BellSoft’s Intel download, exact hash, build and launch still need verification. The existing .NET workflow floats the SDK patch.

## What qualifies as native execution?

### Takeaway

Accept linked runtime services such as allocation, garbage collection and exception handling. Require the application code to execute as locally compiled machine code. Reject translated execution, a JVM or CLR running intermediate code, interpreter fallbacks and Wasm.

### Cited Findings

- [Tally.csproj](../../../sdk/conformance/Tally.csproj) sets `PublishAot`. The [ordinary ExeWiz .NET adapter](../../../src/dotnet.rs) requests self-contained publishing and single-file packaging on macOS. Neither flag requires AOT. [Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) compiles IL without a runtime JIT, requires trimming, excludes dynamic assembly loading and Reflection.Emit, and interprets LINQ expression trees. [WPF and WinForms trimming](https://learn.microsoft.com/en-us/dotnet/core/deploying/trimming/incompatibilities) is disabled.
- [F# 11](https://learn.microsoft.com/en-us/dotnet/fsharp/whats-new/fsharp-11) improves AOT support for formatting and arrays. [VB late binding](https://learn.microsoft.com/en-us/dotnet/api/microsoft.visualbasic.compilerservices.newlatebinding.lateget?view=net-10.0) carries a trimming warning.
- [Native Image](https://www.graalvm.org/jdk25.6/reference-manual/native-image/) compiles reachable code and runtime support. [Java packaging with jpackage](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html) includes a Java runtime. The [compatibility guide](https://www.graalvm.org/jdk25.6/reference-manual/native-image/metadata/Compatibility/) still describes JVM fallback, but the [25.1 release notes](https://www.graalvm.org/release-notes/25.1/) explicitly removed it and made `--no-fallback` ineffective. [Serial GC is the default](https://www.graalvm.org/jdk25.6/reference-manual/native-image/optimizations-and-performance/MemoryManagement/) and Community excludes G1.
- [Kotlin/Native](https://kotlinlang.org/docs/native-overview.html) uses LLVM, a native standard library and tracing GC. Its [collector can pause execution](https://kotlinlang.org/docs/native-memory-manager.html) under allocation pressure.

### Inferences

Keep the EWZ limited to source, declarative metadata and assets. Generate IL, classes and native intermediates locally. Exclude package-supplied project scripts, compiler plugins, annotation processors, binaries and post-build downloads. Allow only reviewed toolchain components outside the EWZ. Treat each desktop toolkit as a separate qualification.

### Gaps

A passing CLI says nothing about Swing, JavaFX, Compose Desktop or a .NET GUI toolkit. A Rust host drawing the window establishes host behavior only.

## Which results would justify enabling a profile?

### Takeaway

Require the same reviewed archive per application to pass on every advertised host. Keep a missing toolchain visible as untested. Block release on a required cell without evidence.

### Cited Findings

- The [lab adapter](../../../src/lab.rs) uses `javac` and `native-image -Ob`. [Native Image metadata checks](https://www.graalvm.org/jdk25.6/reference-manual/native-image/metadata/) allow missing registrations to terminate a test even when the application catches the error.
- [Microsoft’s licensing guide](https://github.com/dotnet/core/blob/main/license-information.md) distinguishes compiler output from its inputs and Windows product terms from Linux/macOS MIT distributions. [GraalVM Community](https://www.graalvm.org/faq/) uses GPLv2 with the Classpath Exception. Oracle’s separate terms restrict fee-based redistribution. Review [BellSoft notices](https://docs.bell-sw.com/liberica-nik/latest/legal/third-party-licenses/) separately. [Kotlin](https://github.com/JetBrains/kotlin/blob/master/license/README.md) and [Scala Native](https://github.com/scala-native/scala-native/blob/v0.5.13/LICENSE.md) identify Apache-licensed original code and third-party components.

### Inferences

Proposed additions to the [qualification catalog](../../reports/EWZ%20platform%20qualification.md) follow.

1. Provision a pinned offline toolchain, SDK, linker and local dependencies. Deny network access, clear user caches and build an independent command. Remove one required pack and repeat. Require an actionable failure with no download attempt or published output.
2. Generate trusted projects with `PublishAot=true`. Restore from the offline feed for the host RID, then run `dotnet publish -c Release -r <RID> --no-restore`. Fail on unresolved trimming or AOT warnings. Exercise C# generated JSON, F# record and union formatting, and VB with `Option Strict On` separately. Reject late binding, dynamic assemblies and interpreted expression execution in this profile.
3. Compile Java with `javac -proc:none -d classes Main.java`. For Kotlin/JVM or Scala/JVM substitute the pinned frontend and include its standard library on the classpath. Build with `native-image --exact-reachability-metadata -cp <classpath> Main -o probe`. Run with `-XX:MissingRegistrationReportingMode=Exit`. Exercise a class name supplied on stdin, a resource and a JNI callback. Omit a required registration as a negative control, then restore it and verify exact output. Exclude runtime class loading.
4. For [Kotlin/Native](https://kotlinlang.org/docs/native-get-started.html) try `kotlinc-native Main.kt -o probe`. For [Scala Native](https://scala-native.org/en/latest/user/sbt.html) use a trusted, preprovisioned project and `sbt nativeLinkReleaseFast`. Reject undeclared JVM-only dependencies.
5. Inspect PE, ELF or Mach-O architecture, build logs, loaded modules and child processes. Launch on a clean native machine without an installed JDK or .NET runtime. Require exact stdout, exit status, persisted state and no VM, JIT or translation. For graphics, record frame times, GC pauses and peak memory during allocation bursts. Test real window creation, input, scaling and shutdown before advertising desktop support.

### Gaps

No redistributable compiler kit was audited. Inventory the exact compiler, linked libraries, SDKs and notices before shipping one. Do not assume permission to repackage vendor development tools from permission to redistribute an application.
