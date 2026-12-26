# Native systems compilers for ExeWiz

## Which existing drivers should ExeWiz use?

### Takeaway

Start with the Go package build. Add single-file Rust, then C17 and C++17 with an installed platform toolchain. Evaluate Zig separately as a language and as a provider of C and C++ tools. Each recipient compiles for the local CPU. The EWZ carries source and declared data only.

### Cited Findings

- The [six-host probe](../../reports/Native%20execution%20for%20ExeWiz.md) recorded Go 1.27.0. The [expanded Tally run](../../reports/Testing%20native%20EWZ%20applications.md) also exercised Rust 1.100.1, C and C++ on all six systems. The [adapter](../../../src/lab.rs) uses `cl` on Windows and `cc` or `c++` elsewhere. Those results cannot identify every driver as Clang or qualify Zig.
- The [Go source lab](../../../src/lab/source.rs) generates a module declaring `go 1.21` and runs `go build -trimpath -buildvcs=false -o <output> .`. The [Go toolchain rules](https://go.dev/doc/toolchain) distinguish the module minimum and language semantics, a suggested `toolchain` directive and the actual compiler. A file's build constraints can change its language version. `GOTOOLCHAIN=local` selects the toolchain supplied with the invoked driver. The [PNGInfo regression](../../native/pnginfo/README.md) observed `3 3 3` for the package and `0 1 2` when naming the file under Go 1.27.0. [Go 1.22 changed loop capture](https://go.dev/doc/go1.22#language).
- [Cargo build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html) and [procedural macros](https://doc.rust-lang.org/reference/procedural-macros.html) execute at build time. [Cargo's frozen mode](https://doc.rust-lang.org/cargo/commands/cargo-build.html) combines locked resolution with offline operation. [Cargo configuration](https://doc.rust-lang.org/cargo/reference/config.html) can come from ancestors. Even direct Rust can [include file contents](https://doc.rust-lang.org/std/macro.include_bytes.html).
- [Zig 0.17.1 downloads](https://ziglang.org/download/) include signed archives for all six hosts. The [0.17 release notes](https://ziglang.org/download/0.17.0/release-notes.html) identify Clang-based `zig cc` and `zig c++`, a Windows ARM64 compiler workaround and Tier 2 Intel macOS. Zig supplies [libc for selected targets](https://ziglang.org/learn/overview/) and supports [direct builds](https://ziglang.org/learn/build-system/).

### Inferences

- Record language version, compiler revision and pack digest independently. Keep the Go lab's module, package invocation, local toolchain, disabled cgo, workspace, user configuration, proxy and VCS lookup. Resolve an absolute verified driver. Match its reported version and host. Allow reviewed standard-library imports and reject file-level version overrides, embedded external inputs and compiler directives outside the profile. Keep the three-closure oracle even when both builds agree. A newer compiler can expose newer library APIs, so test the allowed API set separately.
- Invoke `rustc --edition=2021 --target <triple> --sysroot <root> -C linker=<driver> -O main.rs -o <output>` with matching target standard libraries. For a subsequent Cargo profile, [vendor dependencies](https://doc.rust-lang.org/cargo/commands/cargo-vendor.html) during trusted preparation, validate source hashes and lockfile, generate source replacement rules under an isolated root and run `cargo build --frozen --release --target <triple>`. Reject build scripts, procedural macros, wrappers and package configuration initially.
- Try `zig build-exe main.zig -O ReleaseSafe -target <target> -femit-bin=<output>` with private caches and no package build script. Inspect `zig targets` for the exact release. Test its C and C++ drivers independently against the platform baseline.

### Gaps

The lab resolves tools by name. No verified offline pack, Zig run or general untrusted-source build is established by these results.

## What must each host supply?

### Takeaway

Use a native compiler process and native child on both x64 and ARM64. Pin the platform libraries and linker alongside the compiler. Keep the public interface in C or use process messages.

### Cited Findings

| Hosts | Requirements and proposed selection |
| --- | --- |
| Windows x64 and ARM64 | Use Rust `{x86_64,aarch64}-pc-windows-msvc`. [Rust supports cross-architecture Windows builds with installed components](https://doc.rust-lang.org/rustc/platform-support/windows-msvc.html) and does not support this target from another OS. Use [clang-cl in the matching developer environment](https://clang.llvm.org/docs/UsersManual.html#clang-cl) with `link.exe`, Windows SDK headers, UCRT and import libraries, VC runtime and MSVC STL. Pin [the CRT choice](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features?view=msvc-170) across objects. Test release `/MD` with the matching redistributable. |
| Linux x64 and ARM64 | Use Rust `{x86_64,aarch64}-unknown-linux-gnu` and [Clang's target and sysroot options](https://clang.llvm.org/docs/CrossCompilation.html). Fix startup objects, glibc, ELF loader, linker, compiler runtime, unwinder and libstdc++ to a tested distribution baseline. Check required GLIBC and GLIBCXX symbol versions. [The libstdc++ dual ABI](https://gcc.gnu.org/onlinedocs/libstdc++/manual/using_dual_abi.html) varies independently of C++17. Test musl separately. |
| macOS Intel and Apple silicon | Use Rust `{x86_64,aarch64}-apple-darwin`, Apple Clang `-arch x86_64` or `-arch arm64`, Apple linker, [resolved SDK path](https://doc.rust-lang.org/rustc/platform-support/apple-darwin.html), libSystem and [libc++](https://developer.apple.com/xcode/cpp/). Set the deployment target explicitly. [Go 1.27 requires macOS 13](https://go.dev/doc/go1.27), matching the [preview floor](../../../README.md). [Rust Intel Mac hosts are Tier 2](https://blog.rust-lang.org/2025/08/19/demoting-x86-64-apple-darwin-to-tier-2-with-host-tools/) with reduced upstream testing. |

- [Clang's runtime guide](https://clang.llvm.org/docs/Toolchain.html) warns against passing C++ library objects between implementations. [MSVC compatibility](https://clang.llvm.org/docs/MSVCCompatibility.html) remains incomplete. [Cross-compiling cgo](https://pkg.go.dev/cmd/cgo) requires a target C compiler. [Pure Go can still use OS libraries](https://go.dev/blog/rebuild).

### Inferences

Use `clang -std=c17` or `clang++ -std=c++17` to drive the final link. On Windows use `clang-cl /std:c17` or `clang-cl /std:c++17 /EHsc`. Treat MinGW and MSVC as separate profiles. Export versioned C symbols with fixed-width fields, opaque handles, explicit lengths and owner-provided release functions. Catch exceptions and panics before returning to callers. Keep pure Go on process messages. Test any cgo adapter separately. Use Go OS names `windows`, `linux`, `darwin` and architectures `amd64`, `arm64`. A cross-link only proves output creation.

### Gaps

Minimum OS and driver combinations, exact native linker versions and loaded dependencies still need measurement, especially on Windows ARM64 and Intel Macs.

## What would qualify an offline installation?

### Takeaway

Provision tools once through a trusted channel separate from the EWZ. Reject missing tools before building. Keep redistribution approval separate from technical success.

### Cited Findings

- [Go's license](https://go.dev/LICENSE) requires notices for binary redistribution. [Rust](https://raw.githubusercontent.com/rust-lang/rust/master/COPYRIGHT) generally offers MIT or Apache 2.0 and tracks third-party materials. [LLVM](https://llvm.org/LICENSE.txt) uses Apache 2.0 with LLVM exceptions. The [archived Zig license](https://github.com/ziglang/zig/blob/master/LICENSE) is MIT. Audit each selected archive, bundled headers and runtime separately, including [glibc notices](https://raw.githubusercontent.com/bminor/glibc/master/LICENSES) and [GCC runtime exception conditions](https://raw.githubusercontent.com/gcc-mirror/gcc/master/COPYING.RUNTIME).
- [Apple's agreement, §§2.2 and 2.7](https://www.apple.com/legal/sla/docs/xcode.pdf), limits covered installations and redistribution. [Microsoft's redistribution terms](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170) limit eligible users and files. Require separately licensed local Apple and Microsoft development tools pending review of the proposed end-user workflow.

### Inferences

1. Apply [B01–B11 and R05–R10](../../reports/EWZ%20platform%20qualification.md) per language and host. Stage one identical archive per application on six clean machines. Verify tool manifests and record hashes, CPU baseline, OS, SDK, library versions, effective arguments and environment. Disconnect networking and begin with empty private caches.
2. Run [PNGInfo and the closure regression](../../../scripts/check_source_go.py), Tally and a new independent program per adapter. Compare direct and EWZ builds with independent expected outputs, errors, exits and ABI layout probes. Inspect executable format, imports and running compiler and child architectures. Reject translation and fallback. Repeat from a different path and compare same-target output hashes before signing, explaining any differences.
3. Deny compiler access outside approved read roots and private scratch space. Test network denial, missing headers, hostile configuration, stale libraries, wrong CPU, cancellation and cache replacement. Change one input at a time and verify invalidation. Record cold and warm time, installed size and disk growth. Keep failed results per target.

### Gaps

The exact Zig 0.17.1 distribution notices and rights for automated recipient-side SDK use remain open. No new builds or licensing clearance form part of this study.
