# Native loader and ABI qualification

## Did the intended machine code run on the intended CPU?

### Takeaway

Keep B02 as a file check. Add separate results for native execution, dependency resolution and CPU safety. Apply them to one source archive built locally on physical Windows, Linux and macOS machines, each on x64 and ARM64. These are proposals as of 21 December 2026, with no machine runs claimed.

### Cited Findings

- At revision `3a01367`, [B02](../../reports/EWZ%20platform%20qualification.md) calls [check_compiler_output](../../../src/lab/suite.rs#L165), which compares [selected executable fields](../../../src/package/native.rs#L110) with [the launcher's compiled target](../../../src/package.rs#L57). The [Go experiment](../../../src/lab/source.rs#L72) publishes a checked file without running it. Its compiler setup removes GOOS and GOARCH but leaves GOAMD64 and GOARM64 inherited. Those [Go architecture settings](https://pkg.go.dev/cmd/go#hdr-Environment_variables) can [raise the CPU floor](https://go.dev/wiki/MinimumRequirements).
- Windows exposes [process and native machine values](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2). [Arm64EC can mix native and emulated code](https://learn.microsoft.com/en-us/windows/arm/arm64ec). Apple documents [Rosetta detection](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment). Linux exposes [the executing image](https://man7.org/linux/man-pages/man5/proc_pid_exe.5.html) and [mapped files](https://man7.org/linux/man-pages/man5/proc_pid_maps.5.html).
- Windows resolves [dependent DLL names](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order) even when the first DLL has an absolute path. On glibc, [DT_RUNPATH applies to direct dependencies](https://man7.org/linux/man-pages/man8/ld.so.8.html). Apple documents [run-path install names](https://developer.apple.com/library/archive/documentation/DeveloperTools/Conceptual/DynamicLibraries/100-Articles/RunpathDependentLibraries.html).
- [GCC](https://gcc.gnu.org/onlinedocs/gcc/x86-Built-in-Functions.html) warns that enabling ISA extensions can affect the detector itself. [Linux ARM64](https://docs.kernel.org/arch/arm64/elf_hwcaps.html) exposes OS-supported features through auxiliary-vector flags.

### Inferences

Use the following as Lab subtests under the [existing catalog](../../reports/EWZ%20platform%20qualification.md). P0 blocks a claim for that target or feature. P1 extends coverage and becomes required when advertised. Build every helper from reviewed source on the same host, outside the archive. Keep the existing compile-only path separate. Exclude translation, Wasm, runtime-only profiles and prebuilt app payloads.

| Proposed ID | Fixture and passing observation |
| --- | --- |
| B02.1 P0 | A trusted runner records physical CPU and OS separately. The child echoes a fresh challenge and reports its compiled target while the parent verifies the live image against the build digest. Require exit 0 and matching host, launcher, child and target. On Windows require successful IsWow64Process2, process machine UNKNOWN and native machine equal to the expected PE machine. Exclude hybrid app code. On Mac check the active slice and sysctl.proc_translated using Apple's ENOENT rule. On Linux compare /proc/PID/exe, ELF machine and executable mappings with the physical runner inventory. Fail mismatches. Leave inconclusive evidence unverified. |
| B06.1 P0 | Inspect each locally built image recursively. Record PE immediate and delay imports with [DUMPBIN /IMPORTS](https://learn.microsoft.com/en-us/cpp/build/reference/imports-dumpbin), ELF interpreter, NEEDED, RUNPATH and symbol versions with [readelf -l -d -V](https://sourceware.org/binutils/docs/binutils/readelf.html), or Mach-O library names, rpaths, platform and minimum OS with [otool and vtool](https://developer.apple.com/forums/thread/715385). Compare with the declared runtime and minimum OS. Allow a static ELF profile without a dynamic interpreter. |
| B06.2 P0 | Build app → bridge → leaf where leaf returns 41 and bridge adds 1. Move the output tree, remove build paths from the environment, change working directory and exercise both startup and explicit late loads. Expect 42 and the approved loaded module identities, including the leaf. Compare [loaded Windows paths](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulefilenamew), Linux mappings or dyld image records. Remove the leaf or substitute a source-built incompatible version. Require a diagnostic naming the dependency or missing symbol, no success marker and no fallback to a developer copy. |
| B08.1 P0 | Pin the CPU floor. Vary inherited Go feature flags and verify that the effective target stays pinned or the request fails. Build a baseline dispatcher and a separate optional optimized kernel. Sum 1 through 16 on the oldest supported CPU and on capable hardware. Require 136, a recorded path and no illegal instruction. Force baseline on capable hardware too. Reject a mandatory unavailable feature before starting the child. Never force unsupported instructions. |
| B11.1 P0 | Omit a required export, then link two strong definitions of it with normal strict linker settings. Both builds must fail with symbol and stage, no runnable output or successful cache entry. Restore one definition and require 42 after rebuilding. |

### Gaps

- The [catalog](../../reports/EWZ%20platform%20qualification.md) needs explicit OS, libc, SDK and CPU floors per profile before these checks can establish a support range. A feature override cannot stand in for the oldest physical CPU. No single in-process flag proves physical hardware.

## Can languages actually call one another and recover safely?

### Takeaway

Qualify each direction separately with a small, independently compiled C reference. Keep process-level parity, C ABI compatibility and language-specific exception support as distinct claims.

### Cited Findings

- [Tally](../../../sdk/conformance/README.md#contract) passes arguments to a fresh process. The [Go profile disables cgo](../../../src/lab/source.rs#L111). Shared output alone supplies no in-process ABI evidence.
- [Windows x64](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention) uses four argument positions and shadow space. [Windows ARM64](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions) defines special floating-point aggregate rules. Use the applicable [System V x86-64 ABI](https://gitlab.com/x86-psABIs/x86-64-ABI), [Arm procedure call standard](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst) and [Apple ARM64 rules](https://developer.apple.com/documentation/xcode/writing-arm64-code-for-apple-platforms) for other targets.
- [Different CRT heaps](https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries) make cross-module frees unsafe. [Retained .NET delegates](https://learn.microsoft.com/en-us/dotnet/framework/interop/marshalling-a-delegate-as-a-callback-method) need lifetime protection. [cgo](https://pkg.go.dev/cmd/cgo#hdr-Passing_pointers) restricts retained Go pointers. [Rust](https://doc.rust-lang.org/nomicon/ffi.html#ffi-and-unwinding) distinguishes unwinding and non-unwinding boundaries.

### Inferences

| Proposed ID | Fixture and passing observation |
| --- | --- |
| B09.1 P0 | Compile a C caller and a C library as independent controls. Substitute the adapter on each supported side separately. Compare size, alignment and offsets of a record containing u8, u64 and i16 against the C probe. Round-trip fields 255, 0x100000001 and −7 by value and by pointer, ignoring padding. Check pointer, long and size_t widths separately. |
| B09.2 P0 | Interleave ten i32 values 1…10 and ten doubles 0.5…9.5 in a fixed signature. Verify each position and return sums 55 and 50. Return four floats by value and a 24-byte record. Repeat optimized and unoptimized with separate translation units. A target-specific assembly witness can check stack alignment and preserved registers. |
| B09.3 P0 | Pass bytes 41 00 FF with explicit length 3. Require the exact bytes back, intact guard bytes and one producer-side free per allocation. With capacity 2 require a short-buffer status, required length 3 and untouched output. |
| B09.4 P0 | Register a callback with context 7. Call with 1, 2, 3 and expect 8, 9, 10. Reenter a pure exported function. For retained callbacks, add allocation pressure, invoke from a joined native worker, then unregister and drain before releasing context. A subsequent dispatch must report no handler and leave count at 3. Record synchronous and retained support separately. |
| B10.1 P0 | Raise a controlled exception inside its owning language across two nested cleanup scopes. Catch it before the C boundary, return fixture status 17, record inner then outer cleanup exactly once and succeed on the next call. For abort-only profiles check isolated process termination separately. Test cross-frame propagation only for an explicitly supported unwinding ABI. |
| R10.1 P1 | Stop a disposable child at a known non-inlined leaf in a caller → adapter → leaf chain. Capture the stack and symbolize offline after relocation. Require ordered logical frames and the marked source line. Reject symbols from a different build using [PDB GUID and age](https://llvm.org/docs/PDB/PdbStream.html), [ELF build ID or debuglink CRC](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Separate-Debug-Files.html) or [per-slice dSYM UUID](https://developer.apple.com/documentation/xcode/locating-a-missing-debug-symbol-file). Keep symbols outside EWZ and redact local paths. |

### Gaps

- The [current adapters](../../../src/lab.rs#L333) need explicit import, export, callback, threading and unwind capability declarations. C controls establish individual directions. Test each advertised language pair directly with the same vectors before claiming pairwise interoperability. Existing Go, Node and Python profiles cannot inherit a native FFI result from the Rust host.
