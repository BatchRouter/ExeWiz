# Compiler and language conformance for EWZ

## What distinguishes a correct build from one that just starts?

**Takeaway**

Record three independent results for each language, OS and CPU. Did the tools build an executable for this target? Did that executable run natively? Did it produce the agreed results, including errors and durable state? Passing a small fixture establishes support for the features it exercised.

**Cited findings**

- The [Go experiment](../../native/probe.go) checks the source archive, compiler target, ELF, PE or Mach-O header and expected output. Its [six host records](../../native/host-runs.json) distinguish targets built from targets executed on the current host. These records concern a single Go program.
- The [Tally harness](../../../src/lab.rs) builds a fixed reference sample. It tests six transitions, an invalid event that must return status 2 with empty standard output, and a host-side save round trip. The [archive tests](../../../tests/lab.rs) compare repeated package builds and reject altered fixtures. The [four-language workflow](../../../.github/workflows/native-source.yml) runs C, C++, Go and Rust through the CLI on six hosts. Its [recorded run](https://github.com/BatchRouter/ExeWiz/actions/runs/50815725874) covers these paths. The shared [window](../../../src/lab/window.rs) is a Rust host for the language-specific logic.
- The [SDK v1 contract](../../../docs/sdk.md) defines an environment and local services. Helpers calculate paths. The host can replace UTF-8 saves atomically and limits them to 1 MiB. Applications managing their own files take responsibility for coordinating writes. SDK directories organize state and confer no isolation.
- The [Reproducible Builds definition](https://reproducible-builds.org/docs/definition/) requires the same specified artifacts from the same source, environment and instructions. On Windows, [IsWow64Process2](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2) reports information about both the process and its host architecture. Microsoft documents the special process-machine value used outside WOW64.

**Inferences**

The following are proposed gates. Keep their results separate in the test report.

| Gate | Trial | Pass condition |
| --- | --- | --- |
| Source package | Give each of the six hosts the same archive for a given language. Check the member list against the fixture, including dependencies. Repeat packaging from a second checkout. | The archive matches the reviewed fixture byte for byte. It contains no executable, precompiled object or runtime payload. Distinct languages may have distinct archives. |
| Build | Record OS, CPU, compiler, linker, SDK version, dependency lock, flags and archive digest. Try a clean build and an optimized build. Repeat once offline after provisioning the toolchain. | Each promised configuration builds from declared inputs. A missing dependency yields a specific diagnostic, without silently changing execution mode. Record cold downloads separately. |
| Native execution | Parse the output header and selected slice, then observe the launched process and dependencies on the matching OS and CPU. Confirm the machine and process agree and translation is off. | The tested entry executes as host machine code. A native launcher invoking a language interpreter counts as runtime-assisted. A cross-build with no matching run remains build-only. Mark unknown translation status unverified. |
| Correctness | Feed fixed inputs to an independent reference and to the direct language build, then repeat through EWZ. Compare each result with the reference. | Values, exit codes, byte lengths and intended file changes match. A failure only through EWZ points first to packaging, compiler options, environment or launch behavior. If both builds fail, check the reference and the implementation. |
| Failure handling | Try an unsupported SDK, a truncated input, a changed package, a canceled build and an interrupted save in a disposable profile. | The launcher rejects invalid inputs before using them. No partial build becomes reusable. The last valid save remains intact. A recovery test can start again from the same profile. |

Keep a failing fixture, the smallest input that reproduces it, expected and actual output, and the first failing step. Distinguish skipped, unsupported, build-only, runtime-assisted and native results. A failed correctness check stays visible even when the program exits successfully.

**Gaps**

- The six-host Go evidence does not establish support for arbitrary packages, dependency graphs, process translation detection on every OS, or whole-language compatibility. The [current lab](../../../src/lab.rs) accepts only exact fixtures.
- A per-event subprocess can hide leaks and stale state that appear after hours in one process. A persistent-worker test and a reference set for malformed inputs need separate evidence.

## What belongs in every language and what needs a separate profile?

**Takeaway**

Specify shared behavior at the SDK boundary. Let each binding implement it with the language's own rules. Test additional capabilities only where advertised, and name the unsupported cases explicitly.

**Cited findings**

- [Go integer division](https://go.dev/ref/spec#Integer_operators) truncates toward zero. [Python floor division](https://docs.python.org/3/reference/expressions.html#binary-arithmetic-operations) rounds downward. ECMAScript defines the largest safe integer for [Number](https://tc39.es/ecma262/multipage/numbers-and-dates.html#sec-number.max_safe_integer) as 2⁵³ − 1. The [Java Math specification](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html) sets different error allowances for different mathematical functions.
- Unicode publishes [normalization conformance rules](https://www.unicode.org/reports/tr15/#Conformance) and [normalization and grapheme-boundary test files](https://www.unicode.org/reports/tr44/#Test_Files). Windows has [reserved path components](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file). The [EWZ archive rules](../../../ARCHITECTURE.md) already restrict member paths independently of the user's local directory name.
- The [Windows x64 calling convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170) and [Arm AAPCS64](https://github.com/ARM-software/abi-aa/blob/main/aapcs64/aapcs64.rst#parameter-passing) have different register and stack rules. Rust's [foreign function interface guide](https://doc.rust-lang.org/nomicon/ffi.html#ffi-and-unwinding) describes the risks of exceptions and panics crossing foreign calls.
- Clang provides separate checks for [out-of-bounds access and use after free](https://clang.llvm.org/docs/AddressSanitizer.html), [undefined operations](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html) and [data races](https://clang.llvm.org/docs/ThreadSanitizer.html). Target support varies. The [Go race detector](https://go.dev/doc/articles/race_detector) can only observe executed paths.
- [GraalVM Native Image metadata](https://www.graalvm.org/jdk25/reference-manual/native-image/metadata/) describes how to retain dynamically accessed resources and code. [.NET Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) restricts dynamic loading and runtime code generation.

**Inferences**

These are proposed reference vectors. Store input and expected output together under a versioned test contract. Keep the expected values independent of the binding under test.

| Every binding | Input and expected result |
| --- | --- |
| Functions and control flow | Pass a runtime value through nested calls, a branch and a loop. Sum the squares of integers from 1 through 100. Expect 338350. The empty range returns 0. Check the same function twice in one process. |
| Integer rules | Define truncation toward zero for this operation. For −7 divided by 3 expect quotient −2 and remainder −1. Raise a defined error on divisor zero. Explicit unsigned 32-bit wrapping of 4294967295 + 1 gives 0. Never rely on signed overflow. |
| Numeric interchange | Round-trip 9007199254740993 as a decimal string or fixed-width bytes. It must remain distinct from 9007199254740992. Use a wider integer type where needed. |
| Floating point | Exact binary64 arithmetic gives 1.5 × 2 − 0.25 = 2.75. Preserve the sign of negative zero when exchanging raw bits. Compare NaN by classification unless payload preservation is promised. For approximate functions publish a per-function tolerance and reference precision before measuring. |
| Unicode and bytes | Round-trip `A雪🧭` as UTF-8 bytes `41 E9 9B AA F0 9F A7 AD`. Preserve the distinction between `U+00E9` and `U+0065 U+0301` in raw storage. If NFC is requested, both should return `U+00E9`. Preserve `00 7F 80 FF` in binary storage. Invalid UTF-8 must fail a strict text operation. |
| Files and identity | Use a temporary profile with a space and non-ASCII characters in its path. Verify one- and 64-character valid slot names. Reject empty, 65-character and parent-relative names. Write exactly 1 MiB of ASCII, then try one extra byte. The rejected replacement must leave the previous content intact. A second app ID gets separate data. |
| Error paths | A helper given no SDK context must report that fact. On missing files or a read-only destination, return a documented failure, keep stdout parseable and leave unrelated files unchanged. Exercise each error with the intended permissions. |

Additional profiles need their own evidence.

- **Native calls.** If the SDK adds an in-process interface, call a small reference library in both directions. Use ten integer arguments, then mix integers and doubles. Verify returned values, struct offsets, alignment, buffer lengths and ownership. Exercise empty, exact-fit and one-byte-short buffers. Translate exceptions to status values at the boundary. The current process protocol does not exercise this interface.
- **Memory and concurrency.** Repeatedly allocate, resize and release buffers. Check the release build and separate instrumented builds on supported targets. Start four workers behind a barrier. Each adds 10,000 times to a synchronized counter. Require 40,000 after joining. Cancel a blocked worker, confirm bounded shutdown and repeat with recorded scheduling seeds. Compare invariants rather than a particular completion order. Treat sanitizer reports and missed deadlines as separate failures.
- **Language-specific compilation.** Exercise C and C++ object lifetimes, Rust ownership across callbacks, Go goroutine cancellation, Java reflection and resources, and C# trimming and serialization. For Python and JavaScript, check import resolution and dynamic dispatch. Record the runtime used and never award a native result merely because the wrapper is an executable.

**Gaps**

- The SDK still needs decisions about numeric representation, error codes, text normalization and cross-thread ownership for future interfaces. The proposed vectors do not change SDK v1.
- No finite fixture set proves language-wide correctness. Expand coverage when an application depends on a new feature, and preserve each confirmed regression as a small repeatable case.
