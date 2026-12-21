# Qualifying native EWZ releases

## What does a successful build actually prove?

### Takeaway

Record four results separately for every language and host. Did the same input arrive, did it build, did the OS execute the intended native code, and did the program behave correctly? The existing six-host evidence covers a controlled subset of those questions.

### Cited Findings

- The [original Go experiment](../../reports/Native%20execution%20for%20ExeWiz.md) independently generated a 631-byte archive on six hosts, checked its digest, examined the host output and verified argument and stdin handling. The [probe](../../native/probe.go) checks the ELF, Mach-O or PE header for that particular Go program.
- [The later workflow run](https://github.com/BatchRouter/ExeWiz/actions/runs/50815725874) recorded 24 passing Tally checks, one each for Rust, Go, C and C++ on Windows, Linux and macOS, each on x64 and ARM64. The [workflow at the tested revision](https://github.com/BatchRouter/ExeWiz/blob/aec2c61/.github/workflows/native-source.yml) builds the CLI with desktop features disabled. The [lab at that revision](https://github.com/BatchRouter/ExeWiz/blob/aec2c61/src/lab.rs) matches built-in sample bytes, runs six transitions, checks an invalid action and exercises a save slot. It labels the execution route according to the adapter. It does not independently inspect every resulting process.
- Microsoft describes [Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) as ahead-of-time compilation for a particular runtime target. [GraalVM Native Image](https://www.graalvm.org/jdk25/reference-manual/native-image/) includes the required language runtime and selected library code in the generated native program. Native code can therefore include garbage collection and scheduling.
- [Windows IsWow64Process2](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2) reports information about a process and the native host architecture. [Rosetta](https://support.apple.com/en-us/102527) can transparently run Intel apps on Apple silicon. [Linux binfmt_misc](https://docs.kernel.org/admin-guide/binfmt-misc.html) can route an executable through a registered interpreter, including a transparent handler.

### Inferences

Proposed evidence requirements for each claimed native profile:

| Check | What to keep | Pass condition |
| --- | --- | --- |
| Same input | Release URL, package digest, immutable source revision, manifest, SDK version and declared language profile | A publisher builds one source package per fixture and distributes those exact bytes to all supported hosts. No precompiled app, bundled interpreter, emulator or WebAssembly payload is present. |
| Correct target | OS build, CPU architecture and minimum feature set, compiler target, binary digest, executable type, machine field, selected slice and dynamic dependencies | The actual application matches the intended CPU, ABI and supported OS baseline. Check the child and any executable helpers, including the program that handles each event. |
| Actual execution | Launch path, process architecture, translation evidence and observed runtime dependencies | An isolated test installation runs the compiled output without a developer shell, unrelated language installations or translation. Separate compiler dependencies from execution dependencies. |
| Correct behavior | Fixture version, exact input, output, error stream, status and persistent-state comparison | Match the independent expected result. A matching screenshot or launcher header alone cannot establish this. |

For Windows, compare the process and system architectures and account for the API's native-process sentinel. For macOS, record the executing slice and [translation status](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment). For Linux, use a known host image, inspect the ELF loader and record enabled foreign-format handlers. A native dynamic linker is normal for [dynamically linked ELF programs](https://man7.org/linux/man-pages/man2/execve.2.html). Mark uncertain translation status as unverified. Report interpreter-backed compatibility separately, even when the interpreter itself is a native executable.

### Gaps

- The 24 checks establish behavior on the tested images. They leave independent applications, offline provisioning, physical CPU verification, native desktop launch and other OS versions open. No result here establishes general Python, JavaScript, mobile or console support.
- A production suite needs at least one independently authored command and one independently authored desktop app in addition to the allowlisted Tally fixtures. Rejecting a modified fixture is useful evidence of the lab's boundary, but cannot qualify a general package parser.

## What must a clean offline installation and update survive?

### Takeaway

Test the launcher, source package, compiler supply chain and locally generated output as separate trust decisions. A missing tool, declined permission or interrupted update should leave the previous working installation intact.

### Cited Findings

- [Go toolchain selection](https://go.dev/doc/toolchain) can fetch a compiler automatically. Cargo's [frozen mode](https://doc.rust-lang.org/cargo/commands/cargo-build.html#manifest-options) combines locked dependencies and offline resolution. [Cargo build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html) can execute during a build.
- [SLSA build provenance](https://slsa.dev/spec/v1.2/build-provenance) distinguishes build inputs, resolved dependencies, builder and outputs. The [reproducible-build definition](https://reproducible-builds.org/docs/definition/) requires the same specified artifacts to be recreated byte for byte with the specified source, environment and instructions.
- [ExeWiz's current update contract](../../../docs/updates.md) checks app identity, signing key, update location, version order and target coverage. [The Update Framework](https://theupdateframework.io/docs/security/) identifies rollback, stale metadata and inconsistent package sets as separate update threats.
- Windows evaluates executable signatures over [PE image content](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format/). [Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview) may block unrecognized unsigned programs. [Apple's distribution checks](https://support.apple.com/en-us/102445) include Developer ID and notarization for ordinary downloads outside the App Store. Linux can reject launches on a [noexec filesystem](https://man7.org/linux/man-pages/man2/execve.2.html).

### Inferences

Use a disposable standard-user account with an empty application cache. Run these cases against the exact release candidate.

1. **Validate before building.** Reject a modified manifest, undeclared entry, path traversal, duplicate or case-colliding name, unsafe link, excessive expansion, unsupported profile and incorrect signer. Verify that inspection, cancellation and rejection start no compiler, write no approval and leave data untouched.
2. **Provision offline.** Start once without the required compiler and expect an actionable diagnostic. Then preinstall only the approved compiler, SDK, target libraries and pinned dependencies. Block outbound connections, clear unrelated caches and rebuild. Verify that the compiler, linker and generated app respect their individual policies. Record every attempted download. A build that depends on a warm developer cache fails the clean-offline claim.
3. **Constrain work.** Put time, memory, process and output limits on builds. Use synthetic fixtures to check access to an out-of-scope file and a local test endpoint. Keep signing credentials outside the build environment. If the launcher cannot enforce an advertised restriction, block that claim and disclose the actual account permissions.
4. **Open both ways.** Register the handler with user consent. Download the file through the normal channel with origin metadata preserved. Double-click from Explorer, Finder and a Linux file manager using a name containing spaces and non-ASCII text. Verify that only the requested window appears and receives focus. Run the same package through the foreground terminal. Check literal arguments, working directory, binary stdin, separate output streams, nonzero exits, Ctrl+C and terminal restoration. Verify a TUI in a real terminal and test redirected streams separately. Linux applications should follow the [desktop entry argument rules](https://specifications.freedesktop.org/desktop-entry/latest/exec-variables.html) and [default handler ordering](https://specifications.freedesktop.org/mime-apps/latest/default.html).
5. **Recover from failure.** Interrupt compilation and update at each persistence boundary. Repeat with disk full, read-only storage, a locked executable, two simultaneous launches and an invalid cached output. Verify the last approved version and its data still work. Invalidate reuse when the package, target, toolchain, SDK, flags or applicable policy change. Never execute a partial cache entry.
6. **Upgrade and remove.** Upgrade from the previous supported version with a real save. Reject wrong identities, older versions and lost targets. Revoke consent, reopen, uninstall and reinstall. Preserve unrelated files, another application's associations and user data according to the documented retention choice. Confirm no stale shortcut starts a removed version.

### Gaps

- A package signature cannot establish the OS acceptance of the newly compiled binary. Test the actual downloaded launcher, compiler pack and output on each supported policy configuration without disabling protections.
- Automated tests for the existing [native terminal runner](../../../tests/terminal.rs) and [update rehearsal](../../../docs/updates.md) are starting points. Their results do not transfer automatically to source compilation, cached output or a new updater.

## Which failures block a release and what should be measured?

### Takeaway

Publish a matrix whose cells describe one exact profile and host. Preserve failures and unknowns. Each supported claim needs a passing test in the environment where the claim matters.

### Cited Findings

- GitHub documents the [hosted runner architectures and virtualization](https://docs.github.com/en/actions/reference/runners/github-hosted-runners). The [current native experiment](../../../.github/workflows/native-source.yml) uses labels for both CPU families on three desktop operating systems.
- [Google Benchmark](https://google.github.io/benchmark/user_guide.html#random-interleaving) provides repetition and interleaving to reduce the effect of changes in machine state. The [existing ExeWiz launch study](../../launch.md) measures a specific workload and excludes full EWZ installation and validation.

### Inferences

| Frequency | Host coverage | Release decision |
| --- | --- | --- |
| Each relevant change | Six hosted OS and CPU combinations for each claimed profile, using an identical input digest per fixture | Block the affected profile for a wrong target, unexplained runtime fallback, result mismatch, timeout or missing required result. |
| Each release candidate | Minimum supported and current OS versions, each claimed CPU, clean standard-user session, production distribution path and offline case | Block an affected target for failed ordinary launch, denied required functionality, broken terminal behavior or failed recovery. Stop the whole release for a shared integrity bypass or user-data loss. |
| Each device-dependent claim | Physical Intel and ARM machines as applicable, supported graphics and audio devices, scaling, display and device changes, sleep and resume, battery power | Withhold the affected capability until verified. A virtual display is suitable for renderer regressions and cannot qualify speakers, graphics drivers or energy use. |
| Every speed claim | Same host and power policy, identical verified workload and quality settings, direct native build and named comparison versions | Keep the result scoped to the measured conditions. Withhold a ranking when the work differs, samples overlap materially or failures distort the result. |

Keep a machine-readable row for each case. Include package digest, source revision, SDK and toolchain identities, target and actual host, cache state, policy, fixture ID, expected and actual output, status, duration, run URL and sanitized evidence. Use `pass`, `fail`, `blocked`, `not run` or `unsupported`. A skipped required cell cannot become a pass.

Time compiler provisioning, first verified build, cached launch and steady-state work independently. Start the user-facing clock at invocation and stop at first correct output or the first frame that responds to input. Compare against an equivalent direct native build. Interleave at least 30 runs per comparable condition as an initial experiment, preserve raw measurements and failures, and repeat noisy cases. Report median, p95 with sample count, peak memory, bytes transferred and installed disk size. For games, add frame-time distribution and dropped audio buffers. For laptops, measure energy on physical hardware with display brightness, power mode and workload fixed.

### Gaps

- No universal timing threshold follows from the existing experiments. Define tolerable regression and hardware budgets per workload before examining candidate results. The proposed sample count is a starting point, especially for tail latency.
- The six-host matrix says nothing about untested operating systems, older CPU features, specific Linux distributions, alternate display servers or managed-device policies. List the exact tested configurations and expand only after collecting evidence.
