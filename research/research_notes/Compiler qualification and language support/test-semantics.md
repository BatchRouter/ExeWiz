# Compiler correctness and language semantics

## Which source programs should ExeWiz accept or reject?

### Takeaway

Start with two programs that distinguish Go 1.21 from 1.22 even when the installed compiler is newer. A successful build can silently change the meaning of a loop. The [Go adapter](../../../src/lab/source.rs) requests Go 1.21, and [Go documents the change in loop variable scope](https://go.dev/blog/loopvar-preview).

### Cited Findings

- At revision `cb80d13`, [pack-go and compile-go](../../../src/lab/source.rs) accept a reviewed archive with a manifest and one UTF-8 Go file, normalize CRLF on packing, synthesize a module with `go 1.21`, and build `main.go` with cgo disabled. The command checks the output header and leaves execution to the tester. The [PNG comparison](../../../scripts/check_source_go.py) builds the direct control from a source path in a temporary directory without creating the matching module there.
- The [fixed lab](../../../src/lab.rs) uses approved samples. Its [suite runner](../../../src/lab/suite.rs) reads the [qualification catalog](../../reports/EWZ%20platform%20qualification.md) at compile time. The [lab guide](../../../sdk/conformance/README.md) explains why changing the checklist changes the package digests.
- The [Go specification](https://go.dev/ref/spec#Operator_precedence) defines expression grouping and [constant representability](https://go.dev/ref/spec#Representability). [Go 1.22](https://go.dev/doc/go1.22#language) added integer ranges and per-iteration variables. [GCC test directives](https://gcc.gnu.org/onlinedocs/gccint/Directives.html) separate build stages, expected diagnostics and execution. [Rust UI tests](https://rustc-dev-guide.rust-lang.org/tests/ui.html) normalize platform-dependent paths.

### Inferences

Use the following proposed child IDs in a separate research harness. P0 runs for every candidate on each claimed native target. P1 runs before expanding a feature claim and on compiler upgrades. P2 explores new cases offline. Promote each confirmed regression to P0. Keep one source-only EWZ per fixture across real Windows, Linux and macOS machines on x64 and ARM64. Exclude translation, emulation, Wasm and packaged executables. Use a disposable offline test account for approved native outputs.

| ID and parent | Source or input | Required observation |
| --- | --- | --- |
| SEM01 · P0 · B04/B11 | Put `fmt.Println(2 + 3*4, (2+3)*4)` in a valid main. Repeat with CRLF. Then remove the right operand after the first `*` on a known line. | Both valid forms pack identically and print `14 20\n`. The malformed source packs but fails compilation at the expression on that line. |
| SEM02 · P0 · B11 | At package scope on line 2 use `const n uint8 = 255`, then `256`. Separately replace `var n int = 1` with `var n int = "1"`. Use an empty main. | Controls compile. Require a representability error and an incompatible-type error respectively at `main.go` line 2. |
| SEM03 · P0 · B08/B10 | Capture `i` in three functions appended inside `for i := 0; i < 3; i++`. Invoke them in order after the loop. Separately try `for i := range 3 { fmt.Print(i) }`. | Go 1.21 prints `3 3 3\n` with one Println for the three calls and rejects the integer range. A separate Go 1.22 control prints `0 1 2\n` and accepts the range, printing `012`. Disable experimental overrides and per-file version directives. |
| SEM04 · P0 · B10/B11 | Declare `func twice[T ~int](x T) T { return x+x }` and `type Count int`. Assign `twice(Count(7))` to a Count and print it. Replace the call with `twice("7")` in a separate Println. | Positive prints `14\n`. Negative reports an unsatisfied [type constraint](https://go.dev/ref/spec#Type_constraints) at the call. |

For each negative case use a valid reviewed digest and a fresh output path. Require nonzero build status, the intended stage, file, line and diagnostic category, plus absence of runnable output. Retain the reported column and its unit. Normalize temporary paths and line endings only. Missing tools, digest rejection, timeout, compiler crash or an unrelated linker error fail the test. Rebuild the repaired source as a positive control.

### Gaps

The [compile-only path](../../../src/lab/source.rs) does not expose a language-version selector or a general multi-language runner. Run the 1.22 control directly in a separate matching module until that profile exists. The proposed cases have no six-host results.

## How can the checker distinguish wrong answers from language differences?

### Takeaway

Define the expected answer at the operation boundary. A cross-language SDK operation can demand a common error even when each language handles the raw operation differently.

### Cited Findings

- [Go integer operations](https://go.dev/ref/spec#Integer_operators) define large shifts and the minimum signed integer divided by −1. [Java integer shifts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.19) and [C# shifts](https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/operators/bitwise-and-shift-operators#shift-count-of-the-shift-operators) mask the count. [Rust checked_shl](https://doc.rust-lang.org/std/primitive.u32.html#method.checked_shl) can report absence. [Clang UBSan](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html) detects invalid C/C++ shifts and signed overflow on instrumented paths.
- [Go allows some fused operations](https://go.dev/ref/spec#Floating-point_operators). Its [math package](https://pkg.go.dev/math#Float32bits) exposes binary representations. [Berkeley TestFloat](https://www.jhauser.us/arithmetic/TestFloat.html) supplies independent checks for basic binary operations, with documented limitations for decimal conversion and difficult division and square-root cases.

### Inferences

Read operands at runtime. Store reviewed input bytes, operation, rule, expected bytes or allowed set, and the reference version outside the candidate. A successful command must exit 0 with empty stderr and the complete expected output. Compare the first differing element as well as total length.

| ID and parent | Fixture | Expected result |
| --- | --- | --- |
| SEM05 · P0 · L04/L09 | Shift the 32-bit value 1 left by runtime counts 31 and 32. | Bit pattern `80000000` at 31 for unsigned or Java int. At 32 Go uint32 gives 0, Java int and C# uint give 1, Rust checked shift gives None. In a shared checked operation reject 32 before shifting in every language, especially C/C++. |
| SEM06 · P0 · L04 | Go int32 variables with values −2147483648 and −1. Separately divide by a runtime zero and recover inside the fixture. | Quotient −2147483648, remainder 0. Require a recovered panic marker for zero. Exclude these raw operations from C/C++ differential testing. |
| SEM07 · P0 · L04 | Strict binary32, nearest-even, gradual underflow. Add half an ULP at 1 (`33800000`) to each of `3f800000` and `3f800001`. Halve `00800000`. Multiply `80000000` by +1. | Require `3f800000`, `3f800002`, `00400000`, `80000000` respectively. With +∞ and −∞ as addends require NaN classification. Do not prescribe its payload. |
| SEM08 · P1 · L04 | Binary64 runtime operands `a=1+2^-27`, `b=1−2^-27`, `c=−1`. Test explicit fused multiply-add, then force the product to round before addition. | Exact product is `1−2^-54`. Fused gives `−2^-54`, separate nearest-even gives +0. Permit both for an unconstrained Go expression. Record contraction and fast-math settings. |
| SEM09 · P0 · L05 | For [short-circuit evaluation](https://go.dev/ref/spec#Logical_operators), let probe increment a counter and return true. Evaluate false AND probe, true OR probe, true AND probe, false OR probe. | Cumulative calls `0,0,1,2` and values `false,true,true,true`. Repeat in one process with a reset counter. |
| SEM10 · P1 · L06 | Iterate a Go string made from bytes `41 c3 a9 ff 00 42` using [range](https://go.dev/ref/spec#For_statements). | Byte offsets `0,1,3,4,5`, code points `0041,00E9,FFFD,0000,0042`. A separate strict UTF-8 decoder must reject offset 3. |

### Gaps

These vectors assume the stated floating-point profile. A profile that permits flushing subnormals needs separate expectations. For approximate library functions, pin a high-precision reference and a function-specific bound before testing. No universal ULP allowance follows from these examples.

## How should optimizer defects and suite coverage be investigated?

### Takeaway

Compare packaged and direct builds with the same language mode first. Change one compiler setting at a time and preserve every independently reproducible disagreement.

### Cited Findings

- [LLVM’s testing guide](https://llvm.org/docs/TestingGuide.html) separates regression tests from whole programs. The [Go test driver](https://go.dev/src/cmd/internal/testdir/testdir_test.go) distinguishes diagnostic tests such as [shift1.go](https://go.dev/test/shift1.go) and [const1.go](https://go.dev/test/const1.go) from run tests such as [utf.go](https://go.dev/test/utf.go).
- [Yang et al., PLDI 2011](https://www.flux.utah.edu/paper/yang-pldi11/) generated C programs avoiding undefined and unspecified behavior to compare compilers. [Le, Afshari and Su, PLDI 2014](https://www.vuminhle.com/pdf/pldi14-emi.pdf) changed unexecuted code and compared behavior on the profiled inputs. The equivalence guarantee is input-specific.

### Inferences

- SEM11 · P0 · B04/L09. Replay each fixture directly using the archived bytes, synthesized module, same filename, toolchain, flags and environment. Compare both builds to the independent answer. Repeat directly with [Go compiler optimization and inlining disabled](https://pkg.go.dev/cmd/compile) using `-gcflags='-N -l'`. For C/C++ compare unoptimized and release modes with identical dialect and floating-point rules. Keep unexposed settings labeled direct-only. Investigate EWZ-only differences in staging and flags. If both builds are wrong, recheck source and oracle. Agreement between compilers alone cannot establish correctness.
- SEM12 · P1 · L05/L09. Fold runtime bytes into an unsigned 32-bit sum of squares. Try lengths 0, 1, 15, 16, 17, 31, 32 and 33 with values 1 through n. Check against integer `n(n+1)(2n+1)/6`, including 1496 at 16 and 12529 at 33. Reverse the input, split and combine partial sums, and mutate a branch reached only for byte 255. Require identical answers on the original inputs. Use 255 separately to demonstrate the mutation can change behavior outside that set.
- SEM13 · P1 · B10/B11. Pin the upstream revision, harness, selectors, supported features and exclusions. Report selected, passed, unexpected failure, expected failure, unexpected pass, skipped and unrun counts by target and stage. Run upstream harnesses separately. Adapt only reviewed single-file cases that fit the package contract, preserving the original ID and documenting edits. Count only those replays toward EWZ coverage.
- SEM14 · P2 · L09. Generate bounded, deterministic programs with recorded seeds. Exclude ambiguous evaluation order, races, uninitialized data, invalid shifts, out-of-bounds accesses and overflow outside defined rules. Screen supported C/C++ cases with sanitizers separately. On disagreement, rerun with identical inputs, shrink while preserving defined behavior and the same mismatch, then save source, input, flags, actual and expected observations and the first divergence. Block a claimed profile on unresolved wrong output. Count timeout and crash independently.

### Gaps

No upstream suite, generated campaign or alternate optimization run was executed for these notes. A direct compiler suite measures the toolchain. Each source profile still needs native EWZ execution evidence on every advertised host.
