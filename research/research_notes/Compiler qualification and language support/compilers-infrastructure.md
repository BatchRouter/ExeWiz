# Compiler infrastructure for source-only EWZ

## Which compiler should ExeWiz use first?

### Takeaway

Keep the existing language compilers. For C17 and C++17, qualify a pinned Clang driver on each host. For a small language-neutral experiment, compare Cranelift and LLVM on the same functions generated locally from reviewed source. Keep all compiler-specific representations inside the build worker.

### Cited Findings

- [ExeWiz’s six-host study](../../reports/Testing%20native%20EWZ%20applications.md) records successful C and C++ fixtures. The [lab prerequisites](../../../sdk/conformance/README.md) include platform development tools. Those runs establish neither a single Clang distribution nor a clean offline install.
- [Clang](https://clang.llvm.org/docs/Toolchain.html) provides C-family frontends and a driver. Its `-###` option prints planned commands without running them. The driver selects a linker, compiler support routines, platform libraries and, for C++, a standard library and ABI support. [clang-cl](https://clang.llvm.org/docs/UsersManual.html#clang-cl) also needs the right Windows SDK, UCRT and Visual C++ tools for the Microsoft environment. [LLD](https://lld.llvm.org/) supports ELF, PE/COFF and Mach-O and can produce Windows PDBs.
- [LLVM’s object generation tutorial](https://llvm.org/docs/tutorial/MyFirstLanguageFrontend/LangImpl08.html) sets the target machine and data layout locally. The [C API](https://llvm.org/doxygen/group__LLVMCTarget.html) can emit a file or memory buffer. [LLVM’s compatibility policy](https://llvm.org/docs/DeveloperPolicy.html#ir-backwards-compatibility) covers reading older bitcode back to 3.0, allows loss of debug metadata during upgrades, makes no textual IR compatibility promise and describes C API stability as best effort.
- [LLVM’s portability FAQ](https://llvm.org/docs/FAQ.html#can-i-compile-c-or-c-code-to-platform-independent-llvm-bitcode) explains why preprocessing, constant folding and calling conventions can specialize IR before any machine code exists. [MSVC defines `long` as four bytes](https://learn.microsoft.com/en-us/cpp/cpp/data-type-ranges?view=msvc-170). The [local probe below](#what-did-the-local-probe-establish) illustrates the consequence.

### Inferences

- Start with a fixed driver invocation in a separate worker. Record the target triple, minimum OS, CPU baseline, actual subcommands, SDK and runtime versions and all input digests. Check the planned commands against the approved tool paths. Reject package-supplied flags, plugins, scripts and objects. Keep the compiler pack separate from the source archive. [LLVM warns that hostile inputs can compromise a compiler](https://llvm.org/docs/Security.html).
- Use a native process with argument and byte-stream I/O first. If calls into the SDK become necessary, generate a local C ABI wrapper with fixed-width integers, explicit buffer lengths and opaque handles. Keep allocators and exceptions on their originating side. Let each language frontend own syntax, type checking and runtime requirements.

### Gaps

- No six-host offline Clang pack was tested. Record missing headers, startup objects, import libraries, runtime dependencies and OS trust failures separately. A linker that accepts the target format cannot supply this evidence.

## When would a shared intermediate program help?

### Takeaway

Try a tiny typed program only if maintaining separate toolchains creates a measurable cost. Keep the EWZ source-only by generating this program after verification on the recipient’s machine. Publishing an intermediate program would require a separate profile and a decision to relax the source-only constraint.

### Cited Findings

- [Cranelift](https://cranelift.dev/) is a general Rust code generator targeting x86-64 and AArch64 among others. Its [FunctionBuilder](https://docs.rs/cranelift-frontend/latest/cranelift_frontend/) constructs single-assignment values. [ObjectModule](https://docs.rs/cranelift-object/latest/cranelift_object/struct.ObjectModule.html) defines functions and finishes a native object. The [0.139.0 object writer](https://github.com/bytecodealliance/wasmtime/blob/v52.0.0/cranelift/object/src/backend.rs#L50-L90) recognizes COFF, ELF and Mach-O. This route needs no WebAssembly frontend or execution engine.
- Cranelift offers [None, Speed and SpeedAndSize](https://docs.rs/cranelift-codegen/latest/cranelift_codegen/settings/enum.OptLevel.html). [SourceLoc](https://docs.rs/cranelift-codegen/latest/cranelift_codegen/ir/struct.SourceLoc.html) preserves an opaque identifier. The embedding compiler must map it to source. Version 0.139.0’s [optional DWARF unwind writer](https://github.com/bytecodealliance/wasmtime/blob/v52.0.0/cranelift/object/src/backend.rs#L135-L162) documents a panic on Mach-O when enabled and a no-op on Windows. This limitation concerns that option. Test native stack walking independently.
- [MLIR operation definitions](https://mlir.llvm.org/docs/DefiningDialects/Operations/) can generate builders, parsers and verifiers. [Conversion to LLVM](https://mlir.llvm.org/docs/TargetLLVMIR/) first lowers operations to translatable dialects and then translates them into LLVM IR. Target coverage for that path depends on the downstream LLVM tools. [Bytecode compatibility](https://mlir.llvm.org/docs/BytecodeFormat/) assumes unchanged dialects. Authors can implement upgrades with `BytecodeDialectInterface` and `upgradeFromVersion`. Its [C API](https://mlir.llvm.org/docs/CAPI/) offers no stability guarantee.
- [GCC’s language frontends](https://gcc.gnu.org/frontends.html) include C, C++, Fortran, Ada, Go and D. For a custom frontend, [libgccjit](https://gcc.gnu.org/onlinedocs/jit/topics/compilation.html) accepts constructed code and can emit an object through `gcc_jit_context_compile_to_file` with `GCC_JIT_OUTPUT_KIND_OBJECT_FILE`. [Optimization levels 0–3 and source locations](https://gcc.gnu.org/onlinedocs/jit/topics/contexts.html) support debugging experiments. [Library ABI versioning](https://gcc.gnu.org/onlinedocs/jit/topics/compatibility.html) is separate from [GCC’s nonportable, strictly version-checked LTO bytecode](https://gcc.gnu.org/onlinedocs/gcc/Optimize-Options.html).
- Distribution evidence for libgccjit includes [Debian x64 and ARM64](https://packages.debian.org/trixie/libgccjit0), [Homebrew Intel and Apple silicon](https://formulae.brew.sh/formula/libgccjit) and [MSYS2 Windows x64](https://packages.msys2.org/packages/mingw-w64-x86_64-libgccjit). [GCC 15](https://gcc.gnu.org/gcc-15/changes.html) introduced Windows ARM64 MinGW C/C++ with incomplete variadics and missing C++ exception handling in that release. This historical caveat calls for a version-specific retest.

### Inferences

- Build only the source subset, type and bounds checks, SDK import rules, diagnostics and conformance tests. Specify signed division, overflow, oversized shifts, byte order and out-of-bounds behavior before optimization. Reject unknown operations. Lower the same validated functions to LLVM and Cranelift, then link each against the same trusted local startup code. Pin one coherent set of Cranelift crates.
- Add MLIR if two independently written frontends actually share high-level transformations, such as a checked image loop that can be vectorized. First compare the generated code and diagnostics against direct lowering. Use GCC as an independent source-build comparison where provisioned. Defer embedding libgccjit pending distribution review.

### Gaps

- Windows ARM64 native libgccjit availability remains unverified. No complete pack, exception handling, callback, debugger or speed result follows from a supported CPU, object writer or package listing.

## What can be redistributed?

### Takeaway

Review the compiler pack separately from the program it generates. Keep a file-level inventory of licenses, notices, modified files, source obligations and SDK permissions for each host.

### Cited Findings

- [LLVM’s license and exceptions](https://llvm.org/docs/DeveloperPolicy.html#copyright-license-and-patents), [MLIR’s license](https://github.com/llvm/llvm-project/blob/main/mlir/LICENSE.TXT) and [cranelift-object’s manifest](https://github.com/bytecodealliance/wasmtime/blob/v52.0.0/cranelift/object/Cargo.toml) use Apache 2.0 with LLVM exceptions. The embedded-object exception waives specific conditions for covered portions embedded by compilation. A distributed compiler itself still carries ordinary redistribution obligations under [Apache 2.0 section 4](https://www.apache.org/licenses/LICENSE-2.0).
- [libgccjit source](https://github.com/gcc-mirror/gcc/blob/master/gcc/jit/jit-recording.cc) carries GPLv3-or-later terms. [GPLv3 section 6](https://github.com/gcc-mirror/gcc/blob/master/COPYING3) addresses corresponding source when conveying covered binaries. The [GCC Runtime Library Exception](https://github.com/gcc-mirror/gcc/blob/master/COPYING.RUNTIME) covers specified runtime combinations subject to eligibility conditions. It excludes compiler IR from its definition of target code.

### Inferences

- For LLVM and Cranelift packs, include applicable licenses and notices, mark changes and audit dependencies individually. For GCC, first test an independently installed driver. Before shipping GCC, arrange corresponding source for the distributed build. Review the licensing of any worker linked with libgccjit separately. Do not extend the runtime exception to the compiler library.

### Gaps

- No pack inventory or grant to redistribute Apple or Microsoft SDK files was established. Require an approved local SDK until each proposed distribution has been reviewed.

## What did the local probe establish?

### Takeaway

On 21 December 2026 a single Linux x64 host emitted six matching object headers. Each object still contained the instruction sequence for returning eight. This was an object-generation check only.

### Cited Findings

- Local observation on Linux Mint 22.3, GCC 13.3.0 and Ubuntu libLLVM 20.1.2. Running `printf 'int width(void) { return sizeof(long); }\n' | gcc -x c - -O2 -S -o -` produced `movl $8, %eax`. Clang was absent. The second step used a hand-written analogue of the folded expression, `define i32 @width() { ret i32 8 }`, with the [LLVM C target API](https://llvm.org/doxygen/group__LLVMCTarget.html). It did not translate GCC output into LLVM IR.
- To repeat, initialize X86 and AArch64 target info, target, target MC and assembly printer. Parse that IR in a fresh context per row, set the module triple and target machine data layout, select generic CPU, empty feature string, default optimization, PIC and default code model. Call `LLVMTargetMachineEmitToMemoryBuffer` for an object. Read machine fields at byte offset 0 for COFF, 18 for ELF and 4 for Mach-O. Search for `b8 08 00 00 00 c3` on x64 or `00 01 80 52 c0 03 5f d6` on ARM64. The table records the observed zero-based offsets.

| Triple | Format and machine | Object bytes | Sequence offset |
| --- | --- | ---: | ---: |
| x86_64-pc-windows-msvc | COFF 0x8664 | 330 | 140 |
| aarch64-pc-windows-msvc | COFF 0xaa64 | 332 | 140 |
| x86_64-unknown-linux-gnu | ELF 0x3e | 752 | 64 |
| aarch64-unknown-linux-gnu | ELF 0xb7 | 800 | 64 |
| x86_64-apple-macosx13.0.0 | Mach-O 0x1000007 | 480 | 392 |
| arm64-apple-macosx13.0.0 | Mach-O 0x100000c | 512 | 392 |

### Inferences

- Repeat with Clang compiling the original C source separately for each target. Expect four for Microsoft targets and eight for these Linux and macOS targets. Then retarget the already folded eight. A correct header alongside the wrong Windows value exposes the portability error.
- For [qualification B05, B09, B11 and L09](../../reports/EWZ%20platform%20qualification.md), run one identical independent source package offline on each native host. Compare unoptimized and optimized builds against independent expected bytes and a direct build. Require −7 divided by 3 to yield −2 with remainder −1 under the declared rule, a nested SDK callback to preserve a 64-bit sentinel, and a bad source line to report its original location. Remove a required library and verify that no runnable cache entry appears. Check a debugger breakpoint and stack walk in the unoptimized build. Measure provisioning, compilation, linking, launch and steady-state work separately.

### Gaps

- No objects were saved, linked or executed. No ExeWiz package, Clang frontend, cross-host runtime, debug information or performance claim was tested in this probe.
