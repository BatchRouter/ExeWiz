# Native programs from a source package

## Which languages can serve all six targets?

### Takeaway

Test a single standard-library Go program first. The toolchain supports the six desktop targets and can build pure Go without an external C toolchain. Treat a Rust command, a C window and a graphical game as separate experiments with additional dependencies. [Go target table](https://go.dev/doc/install/source) · [Go reproducible builds](https://go.dev/blog/rebuild) · [Clang target dependencies](https://clang.llvm.org/docs/CrossCompilation.html)

### Cited Findings

- ExeWiz currently compiles Go on the author's machine with `CGO_ENABLED=0`, sets the target and stages an executable. Its native compiler adapters already invoke Cargo and CMake. The proposed source package moves compilation to the recipient, changing which machine must trust and supply the build environment. [Native adapter](https://github.com/BatchRouter/ExeWiz/blob/c429bd875210b22d3d63ece9f370c4ea0068de24/src/builder/native.rs#L85-L134) · [Existing package contract](https://github.com/BatchRouter/ExeWiz/blob/c429bd875210b22d3d63ece9f370c4ea0068de24/ARCHITECTURE.md)
- Go lists `windows`, `linux` and `darwin`, each with `amd64` and `arm64`. The installed Go 1.27.0 also reported all six through `GOTOOLCHAIN=local go tool dist list`. Go 1.27 requires macOS 13 or later. A package that imports C needs a target C compiler when cross-compiling. [Go supported combinations](https://go.dev/doc/install/source) · [Go 1.27 support floor](https://go.dev/doc/go1.27) · [cgo documentation](https://pkg.go.dev/cmd/cgo)
- Rust supports `x86_64` and `aarch64` with `pc-windows-msvc`, `unknown-linux-gnu` and `apple-darwin`. Intel macOS is Tier 2 with host tools, meaning the upstream project checks builds but does not guarantee every test runs. The other five combinations are Tier 1 with host tools. Plan for Visual Studio and Windows SDK components on MSVC, a target linker and libc on GNU/Linux, and Apple tools on macOS. [Rust target table](https://doc.rust-lang.org/rustc/platform-support.html) · [Windows requirements](https://doc.rust-lang.org/rustc/platform-support/windows-msvc.html) · [Apple requirements](https://doc.rust-lang.org/rustc/platform-support/apple-darwin.html)
- C and C++ source can be portable within a carefully chosen API subset. Clang needs the correct target headers, libraries, assembler and linker. Selecting a CPU alone cannot supply them. Zig's release page lists all six native host archives. For 0.17.1 the compressed downloads range from 51 MiB to 96 MiB. Zig exposes a C compiler and a programmable build system. Host archive availability alone cannot establish that an arbitrary C++ dependency chain links on all targets. [Clang cross-compilation](https://clang.llvm.org/docs/CrossCompilation.html) · [Zig downloads and signatures](https://ziglang.org/download/) · [Zig compiler](https://ziglang.org/learn/overview/) · [Zig build program](https://ziglang.org/learn/build-system/)
- .NET Native AOT supports Windows, macOS and Linux on x64 and Arm64. It restricts dynamic loading and runtime code generation. Microsoft does not support Native AOT cross-compilation across operating systems. A recipient-side build must provision the native development tools and the .NET SDK for that host. [Microsoft Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) · [Cross-compilation rules](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/cross-compile)
- Java's GraalVM Native Image needs a local native toolchain and a closed set of reachable application code. Reflection, resources and JNI can need explicit reachability metadata. [GraalVM Native Image](https://www.graalvm.org/latest/reference-manual/native-image/) · [Reachability metadata](https://www.graalvm.org/latest/reference-manual/native-image/metadata/)

### Inferences

- For the first release candidate, allow one reviewed Go main package using a defined subset of standard-library imports. Reject cgo, assembly, precompiled objects and executable hooks. Use a fixed compiler invocation controlled by ExeWiz. Test direct `rustc` with a standard-library-only program next. Toolchain support should be described per language profile and tested dependency set.
- Add a small C example with a fixed SDK header after the two command-line probes. Compare a local Clang toolchain with Zig as a separately supplied compiler. Treat C++ standard libraries, exceptions across module boundaries, external dependencies and compiler-specific ABI as additional gates.
- For C# and Java, investigate source-only inputs with a controlled local build. Compile managed inputs locally first if the archive contract excludes assemblies and class files. Avoid a general MSBuild, Maven or Gradle project runner. A runtime for allocation, garbage collection or scheduling can be linked into native output without interpreting application code.
- A source package discloses the shipped source to recipients. If publishers require proprietary source to stay private, evaluate a separate restricted compiler representation instead of treating compression or package signing as confidentiality.

### Gaps

- No six-machine results for arbitrary Rust, C++, Zig or managed projects. No verified general-purpose native route here for dynamic Python or JavaScript apps, plug-ins downloaded after compilation, or binary-only dependencies. No claim that every OS-specific API has a portable equivalent.

## How can the user build and run offline?

### Takeaway

An offline first launch requires the matching toolchain and SDK on the machine ahead of time. A language-specific compiler pack can be provisioned once with ExeWiz, separately from application packages. [Go toolchain selection](https://go.dev/doc/toolchain) · [Go releases](https://go.dev/dl/) · [Cargo vendor](https://doc.rust-lang.org/cargo/commands/cargo-vendor.html)

### Cited Findings

- Go can select and fetch a newer toolchain automatically. `GOTOOLCHAIN=local` fixes selection to the bundled toolchain. `GOENV=off` disables the per-user configuration file, and `GOWORK=off` prevents workspace discovery. Vendoring makes build commands use a local dependency tree. Commands such as `go mod tidy` can still contact the network. [Go toolchains](https://go.dev/doc/toolchain) · [Go commands](https://pkg.go.dev/cmd/go) · [Vendoring behavior](https://go.dev/ref/mod#vendoring)
- Go documents `CGO_ENABLED=0` and `-trimpath` as a way to remove the host C toolchain and source directory from pure Go build inputs. [Go reproducibility study](https://go.dev/blog/rebuild)
- Cargo can vendor dependencies and use `--frozen` for locked, offline resolution. Cargo build scripts and Rust procedural macros can execute during compilation with access to host resources. Zig's build system also evaluates project code. [Cargo vendor](https://doc.rust-lang.org/cargo/commands/cargo-vendor.html) · [Cargo build options](https://doc.rust-lang.org/cargo/commands/cargo-build.html) · [Build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html) · [Procedural macros](https://doc.rust-lang.org/reference/procedural-macros.html) · [Zig build system](https://ziglang.org/learn/build-system/)

### Inferences

- Provision a versioned per-host compiler pack using a trusted distribution channel. Record compiler, linker, target libraries, SDK, license notices and digests. Keep the pack outside the app-controlled directory. Resolve its executable by trusted absolute path. Give the user a clear missing-pack error on an offline machine. Package authors should never supply a compiler URL or a shell command.
- Approve the build before compiling unknown source. Use a separate low-privilege worker with a private build directory and a minimal environment, restricted filesystem access, disabled network and resource limits. A compiler can read host files through source directives. A package-manager offline flag alone gives no isolation.
- Key a compiled result to verified source and assets, compiler pack digest, target/ABI, CPU feature baseline, SDK and build flags. Compare two independent clean builds from different directories before claiming reproducibility. Compare the same target and toolchain. Signatures, timestamps and different target formats need separate handling. A matching source signature authenticates the source, while the generated native output requires its own integrity and platform checks.

### Gaps

- Offline compiler redistribution terms and the installed footprint still need a separate review for each chosen toolchain, SDK and OS. Benchmark full cold installs, a warm compiler cache with a new app and repeated app starts independently.

## What demonstrates a native desktop and game?

### Takeaway

The existing SDK can support a native command experiment now. Use a separate native graphics and windowing experiment to test the first desktop and game. [SDK v1](https://github.com/BatchRouter/ExeWiz/blob/c429bd875210b22d3d63ece9f370c4ea0068de24/docs/sdk.md) · [SDL3 window creation](https://wiki.libsdl.org/SDL3/SDL_CreateWindow) · [wgpu native shaders](https://github.com/gfx-rs/wgpu#tracking-the-webgpu-and-wgsl-draft-specifications)

### Cited Findings

- SDK v1 passes app metadata and durable storage directories to native children. The paths organize data and do not enforce permissions. [ExeWiz SDK](https://github.com/BatchRouter/ExeWiz/blob/c429bd875210b22d3d63ece9f370c4ea0068de24/docs/sdk.md)
- The new [standalone probe](../../native/probe.go) accepts a byte-for-byte match to a local fixture containing a manifest and [one Go source file](../../native/fixture/main.go). It rejects a changed archive and builds the selected targets in a temporary directory. It checks executable headers, then runs the matching host target with a literal argument and standard input. Its format is experimental. The existing [launcher benchmark](../../launch.md) measures another workload and excludes package verification and staging.
- The [Linux x64 run](../../native/linux-x64.json) records Go 1.27.0, a 631-byte source archive and six target headers. Only Linux x64 executed. Its build took 5,825 ms and produced 2,367,943 bytes. The other five targets were cross-built and inspected. Each target has a single time sample, so the results cannot rank compilers or predict first-launch latency across machines. The archive size excludes the compiler and all installed host tools.
- SDL3 requires main-thread window creation. Its GPU API uses different shader formats for Vulkan, Direct3D 12 and Metal. Native wgpu uses Naga to translate WGSL for the selected platform API. [SDL3 window](https://wiki.libsdl.org/SDL3/SDL_CreateWindow) · [SDL3 GPU](https://wiki.libsdl.org/SDL3/CategoryGPU) · [wgpu shader translation](https://github.com/gfx-rs/wgpu#tracking-the-webgpu-and-wgsl-draft-specifications)

### Inferences

1. Reproduce the same package digest on all six systems. Inspect ELF, PE and Mach-O architecture fields, then require native execution on each matching OS and CPU. Record input and output, working directory, exit status, startup latency, compiler version, display session and whether CPU translation is active. Count cross-builds and native launches separately.
2. Run a trusted source-only window example with a versioned native SDK installed alongside ExeWiz. Begin with a narrow C-compatible interface per target, explicit buffer lengths and ownership, fixed-width values and opaque handles. A direct C dependency from Go changes the no-cgo assumptions. For the first GUI test, use C with the native SDK or supply a separate native window service with a documented protocol. Keep ordinary programs out of the launcher's address space.
3. Double-click the same package under Explorer, Finder and Linux desktop file managers. Verify startup, focus, keyboard, text input, resize, DPI, accessibility and close on all six targets. Test package arguments independently from the desktop path, including a working terminal session and redirected input.
4. For games, retain source-form shaders. Exercise a deterministic simulation and a software-rendered reference first, then test device creation and rendering on each real GPU backend with WGSL or other supported source. Report frame-time distributions, device and driver, shader compilation, controller input, audio and loss of device. A fixed simulation result and tolerance-based image comparison are more useful across GPUs than demanding byte-identical hardware rasterization.

### Gaps

- The fixture does not establish a general package parser, safe build isolation, portable user interface, signing approval, upgrade behavior or game performance. Until real host runs are available, a valid target header establishes only that the compiler emitted the expected format and architecture.
