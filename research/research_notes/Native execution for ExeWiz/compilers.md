# Portable compiler input for native ExeWiz builds

## What could the same package carry to all six machines?

### Takeaway

A practical first experiment is one small program in a versioned, typed representation compiled locally to a native object and linked into a native process. The package can omit all machine code and WebAssembly. Each recipient still needs a compatible ExeWiz compiler, linker and platform support. This is a proposed design.

### Cited Findings

- [ExeWiz’s current package contract](../../../ARCHITECTURE.md) is documented in the repository. The public [0.5.1 architecture](https://github.com/BatchRouter/ExeWiz/blob/v0.5.1/ARCHITECTURE.md) uses native builds or a web, Lua or WASI build. The [December 19 plan](../../plan.md) proposes future Wasm compilation. The [local timing report](../../launch.md) measures a separate Wasmtime program and a Rust executable. It excludes package verification and staging.
- [Cranelift](https://cranelift.dev/) accepts a frontend’s intermediate representation (IR) and emits machine code for x86-64 and AArch64, among other architectures. Its use by Wasmtime is one application. A direct frontend can use the compiler independently. The [object writer at v52.0.0](https://github.com/bytecodealliance/wasmtime/blob/v52.0.0/cranelift/object/src/backend.rs#L50-L75) recognizes ELF, COFF, Mach-O, x86-64 and AArch64. [Calling conventions](https://docs.rs/cranelift-codegen/latest/cranelift_codegen/isa/enum.CallConv.html) include System V, Windows fastcall and Apple AArch64.
- [Cranelift's object writer notes at v52.0.0](https://github.com/bytecodealliance/wasmtime/blob/v52.0.0/cranelift/object/src/backend.rs#L135-L161) document a specific limit. Enabling its optional System V unwind output has no effect on Windows and panics when finishing Mach-O output. This concerns that option. It does not rule out generating Mac objects.
- [Clang's toolchain guide](https://clang.llvm.org/docs/Toolchain.html) separates the creation of a machine-code object from linking the runnable executable. [Clang's cross-compilation guide](https://clang.llvm.org/docs/CrossCompilation.html) describes the separate target choice, toolchain, headers and libraries. Emitting six objects alone cannot establish that six apps start.
- [MLIR's bytecode format](https://mlir.llvm.org/docs/BytecodeFormat/) supports serialization and versioning. The compatibility promise assumes unchanged dialects. A dialect that evolves needs its own versioning and upgrade logic. [MLIR's LLVM conversion guide](https://mlir.llvm.org/docs/TargetLLVMIR/) explains conversion of operations to lower-level dialects and final translation to LLVM IR. Even the default integer width of the index type depends on data layout during conversion.
- [QBE's own targets](https://c9x.me/compile/) list amd64 Linux and macOS, arm64 and riscv64. The page offers no six-target Windows, Linux and macOS commitment. [Rust's platform support table](https://doc.rust-lang.org/rustc/platform-support.html) lists all six desired host triples with differing levels of support.

### Inferences

- Test two paths with the same pure computation and platform service. First use a reviewed source file built locally by an approved compiler, with no build scripts, to establish a native baseline. Separately define a small language-neutral instruction set, validate it and lower it directly into Cranelift using its Rust APIs. Compile a local object, link it with the installed ExeWiz startup code and SDK for that target, and run the resulting process. The second path avoids shipping source in a particular language. Both defer machine-code creation to the recipient.
- Keep Cranelift IR or LLVM IR internal. The smallest durable public contract could be a typed sequence of functions, basic blocks, scalar operations and declared calls. A custom MLIR dialect is worth evaluating if several frontends need shared transformations. It adds a dialect, lowering passes, versioning and a compiler distribution to maintain. Measure these costs against a small independent decoder and a direct backend.
- Record compiler, target support library and linker footprint separately from app bytes. The one-file distribution promise concerns each app. A user without a compiler or OS development tools needs an installer that supplies the necessary components or reports a precise prerequisite.
- Keep early tests free of exceptions and unwinding across the SDK boundary. Measure cold verification, compilation, link, trust checks, first frame or first response, warm start and steady-state work individually. Compare optimized output from the same source and target. The previous Wasmtime numbers cannot rank these approaches.

### Gaps

- No six-machine run, link, signing, first-launch or graphical workload measurement follows from these compiler documents. Test real Windows ARM64 and Intel macOS installations early. Record each as generated, linked, launched and output-verified separately.
- A general frontend for large existing Rust or C++ apps has no demonstrated cost estimate here. A standalone numeric example establishes a much smaller result.

## Why would ordinary LLVM bitcode fail and what did PNaCl solve?

### Takeaway

Portable input must preserve the information needed to build for the eventual machine. A standard compiler targeting the developer’s OS can discard that information before an LLVM file is written. PNaCl is a useful precedent for setting a separate platform contract before compiling.

### Cited Findings

- [LLVM’s C and C++ FAQ](https://llvm.org/docs/FAQ.html#can-i-compile-c-or-c-code-to-platform-independent-llvm-bitcode) explains that preprocessing selects platform branches, expressions such as the size of a long become constants, and the frontend encodes details of the target application binary interface (ABI).
- [LLVM’s language reference on data layout](https://llvm.org/docs/LangRef.html#data-layout) explains that optimizers reason about layout and expect agreement with the code generator. Omitting the layout selects defaults that still influence optimization. [LLVM’s compatibility policy](https://llvm.org/docs/DeveloperPolicy.html#ir-backwards-compatibility) promises reading older bitcode from 3.0 onward while giving no such general guarantee for textual IR. Loading an old file and retargeting its meaning are separate problems.
- On [64-bit Windows](https://learn.microsoft.com/en-us/windows/win32/winprog64/abstract-data-models) a C long is 4 bytes while pointers are 8. On [64-bit macOS](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/Cocoa64BitGuide/MovingTo64Bit/MovingTo64Bit.html) both are 8 bytes. The [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170) defines four argument registers, caller-provided stack space and rules for aggregate passing. [Windows ARM64](https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions?view=msvc-170) reserves x18 and has distinct variadic rules.
- Chromium’s original [PNaCl bitcode ABI design](https://chromium.googlesource.com/playground/chromium-org-site/%2B/55bf8b3e62e8109baf1e778bd9c8d811b6109070/nativeclient/pnacl/stability-of-the-pnacl-bitcode-abi/index.md) selected an explicit little-endian 32-bit target and ILP32 data model. It proposed a restricted, stable subset of LLVM operations, a final transformation to make inputs conform, validation and a sandboxed translator. The document explicitly identifies maintenance costs when LLVM evolves. It is a historical design proposal.
- Local check on 2026-12-21 with rustc 1.100.1 used the [documented target configuration query](https://doc.rust-lang.org/reference/conditional-compilation.html). All six triples below reported little endian and 64-bit pointers. The environment and OS differed. This queried compiler metadata only.

```bash
for target in {x86_64,aarch64}-{pc-windows-msvc,apple-darwin,unknown-linux-gnu}
do
  echo "$target"
  rustc --target "$target" --print cfg | grep -E '^target_(arch|endian|env|os|pointer_width)='
done
```

### Inferences

- A useful failure case is a file record containing two native long fields. The writer may already have turned the byte count into 8 on Windows and 16 on macOS. Changing a module’s target label cannot recover the author’s intended record format. Use explicitly sized fields and define serialization independently from native struct layout.
- Borrow PNaCl’s separate target definition, narrow instruction set, versioned semantics, checks and separation of translation from execution. The original 32-bit pointer choice conflicts with the earlier [large-memory requirement](../../capabilities.md). A first six-target experiment can specify little-endian data and 64-bit lengths while keeping OS handles opaque.
- Define signed and unsigned comparisons, overflow, oversized shifts, division by zero, conversion and alignment explicitly. Reject unsupported operations before lowering. Use fixed-width scalars and byte spans for the first SDK calls. Generate target-specific wrappers locally for struct returns, calling conventions and platform data types. Keep variable argument lists, foreign exceptions, inline assembly, unmanaged calls by symbol and platform-specific intrinsics outside version one.

### Gaps

- PNaCl’s design gives no production assurance for a new 64-bit representation or third-party language adapters. Test old packages with new decoders, mismatched versions, rejected operations and identical observable results on each host. Include signed arithmetic, file serialization, Unicode, argument passing, error returns and nested native calls.

## What must an authoring tool and runtime guarantee?

### Takeaway

Start with an explicit programming model and a real platform service. A local compiler can generate native code from reviewed input, but it does not automatically make arbitrary projects portable or safely confine that code.

### Cited Findings

- [Rust conditional compilation](https://doc.rust-lang.org/reference/conditional-compilation.html) selects code according to the compilation target. [Cargo build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html) run on the build host and can influence linking. [Rust procedural macros](https://doc.rust-lang.org/reference/procedural-macros.html) execute during compilation and share compiler resources, including access to the filesystem.
- [LLVM’s security policy](https://llvm.org/docs/Security.html) explicitly warns that malicious source or bitcode can cause code execution in its compiler stack. It excludes a range of untrusted-input failures in frontends, optimizers and code generators from its security-sensitive scope.
- [ExeWiz’s 0.5.1 architecture](https://github.com/BatchRouter/ExeWiz/blob/v0.5.1/ARCHITECTURE.md) binds approval to package identity and checks the extracted files before reuse. Its present native mode runs with the user’s permissions. The [earlier proposal](../../plan.md#security-and-trust) relies on a different execution model for sandbox guarantees.

### Inferences

- A Rust or C++ frontend should compile for the portable contract before target-specific preprocessing, ABI lowering or optimization bakes in host choices. A plain release build or an ordinary emitted bitcode file cannot serve as the general exporter. For a source-based experiment, keep a fixed compiler invocation, no arbitrary build commands, no package-supplied plugins or linker switches, no network resolution and one pinned SDK.
- Treat the compiler, linker and final program as separate trust boundaries. Verify the signed package and explicit execution approval before compiling untrusted content. Isolate the build with OS controls and bounded resources. Use trusted local startup code, link inputs and compiler paths. A list of declared SDK calls alone cannot restrict native code that can directly access memory or issue system calls. Unless tested OS confinement or equivalent enforcement exists, show the full native access warning.
- Bind any cached result to the verified package digest, format and SDK versions, target OS, architecture, ABI, CPU feature baseline, compiler, linker, flags and runtime libraries. Use private storage, atomic publication and integrity checks. Reject mismatches and recompile locally. Keep a portable package immutable. A package signature authenticates input, and native output needs separate trust treatment.
- Require the same package digest on all six systems. Run an app that reads a UTF-8 argument, computes a known result, writes output through a documented host call and returns a chosen status. Then run one event-driven window with a native input callback. Record package contents, generated file type and ISA, link and startup results, output agreement, cache invalidation and refusal when compiler or SDK support is absent. Prohibit silent fallback to another execution model in this test.

### Gaps

- No native isolation, signing acceptance, large-game compatibility, source confidentiality or performance superiority is established. Some existing programs would need source changes, especially those depending on OS APIs, binary libraries, assembly or language runtimes.
