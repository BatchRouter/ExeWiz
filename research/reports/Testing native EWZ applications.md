# How to test native EWZ applications

Keep **one versioned ExeWiz SDK** and a small binding for each language. Give every supported computer the same source package for a particular app, then test the program that computer builds. Start with the same small app in each language so a wrong result is easy to reproduce. The [expanded six-host run](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730) passed 34 native builds and 12 runtime compatibility checks. Two Java builds were unavailable. The remaining question is whether an independently authored app can build offline, launch from a file manager or terminal, and keep working after an update on each advertised system.

## One package format can support several compilers

The portability promise applies to **one app at a time**. A Go publisher should be able to give the same file to a Windows ARM64 user and an Intel Mac user. The computers will produce different machine code. A Rust implementation of the same app will have its own source archive. All three builds must agree on observable behavior. Keep the package rules, SDK version, error handling, storage conventions and fixtures together. Put language-specific code in small bindings and compiler adapters. Put file associations, windows, audio devices and other OS services in the native host. Split a binding into its own repository only when independent release schedules or maintainers justify the coordination cost.

The [SDK v1 helpers](../../docs/sdk.md) already share app identity and storage conventions. Tally uses arguments, exit codes, files and standard output to communicate with a child process. This makes its logic easy to test in isolation. If a future binding calls native functions directly, give it a separate test for calling conventions, ownership, alignment, buffer length, callbacks and error propagation. Ordinary compiler output can already contain platform-specific assumptions about type sizes and calling conventions, even before the linker runs ([LLVM portability FAQ](https://llvm.org/docs/FAQ.html#can-i-compile-c-or-c-code-to-platform-independent-llvm-bitcode)).

| Route | What travels in the file | What the result establishes |
| --- | --- | --- |
| [Released ExeWiz 0.5.1](https://github.com/BatchRouter/ExeWiz/blob/v0.5.1/ARCHITECTURE.md) native installer | Prebuilt platform binaries and resources | A matching build can be extracted and launched. This tests distribution. Web, Lua and WASI packages have their own execution paths. |
| [Go experiment](../native/probe.go) | A manifest and Go source, 631 bytes in total | Six hosts independently created identical package bytes, checked the generated executable header and ran a known command ([recorded results](../native/host-runs.json)). |
| [Tally lab](../../src/lab.rs) | One of eight exact reference archives with source and SDK helpers | ExeWiz recognizes the whole archive before invoking a fixed adapter. The tests cover these particular programs. The lab rejects arbitrary projects. |
| Proposed public source profile | Declared source, assets, dependency identities and SDK requirements | This needs an independent package reader, trusted toolchain provisioning, isolation and failure recovery before general distribution. |

Java and C# illustrate why the language name alone is insufficient. A compiler can include runtime services such as garbage collection in a native executable. Reflection, resource discovery, dynamic loading and generated code need explicit coverage for each build mode ([GraalVM Native Image](https://www.graalvm.org/jdk25/reference-manual/native-image/), [reachability metadata](https://www.graalvm.org/jdk25/reference-manual/native-image/metadata/), [.NET Native AOT](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/)). Tally's JavaScript adapter starts Node and its Python adapter starts Python. Report those as compatibility results even when the shared window is a native process.

## The first 24 checks covered behavior

On 21 December 2026 the [hosted workflow at aec2c61](https://github.com/BatchRouter/ExeWiz/blob/aec2c61/.github/workflows/native-source.yml) built the CLI with desktop features disabled. Rust, Go, C and C++ each passed on six OS and CPU combinations. The [tested harness](https://github.com/BatchRouter/ExeWiz/blob/aec2c61/src/lab.rs) checked six count transitions, rejection of an unknown event and an SDK save round trip. The save operation ran in the host. The test identified each execution route from its adapter. It did not independently verify every child process architecture, exercise the window or run the later media checks.

## Results from the expanded run

On 21 December 2026, [revision 069b597](https://github.com/BatchRouter/ExeWiz/tree/069b597d297ebf15a2269ce838be505fa7032d8e) generated all eight archives independently on each runner. All 48 archive hashes matched the [reference list](../../sdk/conformance/SHA256SUMS). Each executable produced by a native compiler passed the host's format and CPU check. The [test driver](../../scripts/check_lab.py) then checked six transitions, invalid input, exact UTF-8, RGBA and PCM bytes, truncated input and saved state. Each row links to the build log.

| Host | Native passes | Runtime passes | Coverage |
| --- | ---: | ---: | --- |
| [linux-arm64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341904) | 6 | 2 | All eight exercised |
| [linux-x64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341877) | 6 | 2 | All eight exercised |
| [macos-arm64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341881) | 6 | 2 | All eight exercised |
| [macos-x64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341625) | 5 | 2 | Java unavailable |
| [windows-arm64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341824) | 5 | 2 | Java unavailable |
| [windows-x64](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730/job/156846341250) | 6 | 2 | All eight exercised |

All six hosts compiled C, C++, Rust, Go and C# Native AOT. The [workflow](../../.github/workflows/native-source.yml) also used GraalVM Community JDK 25 Native Image where the pinned release provided a matching download. JavaScript ran under Node and Python used its interpreter. The logs show Rust 1.100.1 and Go 1.27.0 across all six hosts. The workflow requested .NET 10.0.x and Node 24. A full record of system linker versions and dynamically loaded libraries remains outstanding.

An earlier Windows run exposed an archive difference before execution. The ZIP creator system depended on the host. Setting that field explicitly restored identical package bytes. Keeping a digest for every input catches this regression even on hosts where a given compiler is unavailable.

The same eight fingerprints below were tested on Linux x64 locally. Only the local virtual display test checked the window and keyboard. Hardware playback, native accessibility, GPU behavior and device changes still need separate evidence.

| Sample | Execution route | SHA-256 of tested source archive |
| --- | --- | --- |
| C | Native | `2698b5ff357aeebfe1e0ca7b010e75482ff6b395dd4bc8824282e1c5916ef56c` |
| C++ | Native | `045aa7c28302820eb7defb2363bd3ca7589c87f9665a3c71061e4659ea3f8f31` |
| Go | Native | `a092b3750599d9c1cd690d30b80abb0a8a1da3288bef8b172ac7c91c5262c399` |
| Rust | Native | `5cc0b58f3a4cf5b8040c61e53664295591e20050f193e2547f3e5742d821dae3` |
| C# | Native AOT | `d2205b4b9714a66be3f33deb4587bd4bffec438bd6df259ad6c8eb4aa7736fc7` |
| Java | Native Image | `fb4e2dc4eb5829c03134061e0a7e03e63cce4347c3f8178403424825a7b15770` |
| JavaScript | Node | `d6cfe7c0ed2259dda163e11e88bc24002244ae15226915d2ace0e54c6d57a15c` |
| Python | Python interpreter | `755f183d0fe832d4c4691f070c8a044d551f4c00ab123f20b108ff0db8254218` |

To reproduce the checks, use a checkout containing the [media fixture](../../src/lab/media.rs) and provision the [sample toolchains](../../sdk/conformance/README.md). Run these commands from the repository root in a development environment with the default Cargo output directory. The Python script creates a temporary profile. Omitting the language arguments runs all eight samples. The last command requires Linux, Xvfb, xdotool and Pillow.

```sh
cargo build --locked --bins
python3 scripts/check_lab.py target/debug/ewiz rust go c cpp
python3 scripts/check_lab.py target/debug/ewiz
python3 scripts/check_lab_window.py target/debug/ewiz
```

## Eleven checks identify where an app fails

Run the following checks in order. The first four apply to every binding. Checks 5–7 apply to the capabilities a product offers. Checks 8–10 qualify the deployed application. Check 11 establishes what can be claimed about its speed. These are proposed acceptance criteria beyond the recorded results above.

| Priority | What to exercise | Required result |
| --- | --- | --- |
| 1. Package and build | Create one archive per fixture, distribute the exact bytes, repeat clean and optimized builds. Try missing tools and unsupported versions. | Identical input digest across hosts. No prebuilt app, WebAssembly module, interpreter or emulator in a source-only archive. A missing dependency gives a specific error. |
| 2. Native execution | Inspect PE, Mach-O or ELF, CPU, selected slice, dynamic libraries and the actual child process. Run on the promised OS and CPU. | The process doing the application work runs on the target architecture. Record translation and runtime dependencies. A cross-build alone earns a build-only result. |
| 3. Functions and math | Exercise nested calls, loops, branches, zero and negative values, division by zero, overflow, floating point and repeated calls. | Sum of squares from 1 to 100 equals 338350. Under truncation toward zero, −7 divided by 3 gives −2 with remainder −1. Preserve 9007199254740993 as integer bytes or decimal text. Set tolerances per approximate function before testing. |
| 4. Text, files and state | Use accented text, emoji, combining marks, embedded zero bytes, non-ASCII directories, invalid names and a failed save. Reopen with a fresh process. | Raw bytes survive. Normalization occurs only when requested. An interrupted or oversized replacement leaves the prior save readable. Two app IDs keep separate data. |
| 5. Images and graphics | Transform raw pixels, decode PNG, composite on light and dark backgrounds, resize, animate with a fixed clock, lose and recreate the graphics device. | Exact integer buffers, correct channels and opacity, agreed state at each simulated tick and recovery with state intact. Record the actual graphics backend. |
| 6. Sound | Process a known waveform, mix channels, vary block sizes, change devices and test silence and unavailable output. | Correct frames, sample order and gain. Verify stream continuity and physical output separately. |
| 7. Window, input and accessibility | Activate each action by keyboard, mouse and accessibility interface. Move between displays, change scale, edit composed text, close and reopen. | One input causes one action. Focus, hit areas, visible text, accessible count and persistent state agree. |
| 8. Memory and concurrency | Run a persistent worker, allocate and release buffers, cancel blocked work, suspend and resume, run four synchronized workers with 10,000 increments each. | Final count 40,000. No hangs, unbounded resource growth, memory errors or races in the exercised paths. Set resource limits before the run. |
| 9. Trust and permissions | Alter the archive, decline the build, deny file and network access, exceed build limits and invalidate the cache. | Rejection runs no compiler. Enforced restrictions hold for compiler and app independently. No partial output becomes executable. |
| 10. Installation and recovery | Download normally, double-click, launch from a terminal, interrupt an update, reinstall and remove. | File origin and OS protections stay intact. Literal arguments, stream separation, exit status, cancellation, terminal restoration, prior saves and agreed removal behavior survive. |
| 11. Performance | Compare direct native and EWZ builds of the same workload on the same machine and power policy. | Verify identical work first. Report provisioning, first build, first response, warm launch and steady-state work separately, with failures and resource use. |

A test must specify its own expected answer. Go integer division and Python floor division disagree on negative inputs ([Go specification](https://go.dev/ref/spec#Integer_operators), [Python expressions](https://docs.python.org/3/reference/expressions.html#binary-arithmetic-operations)). The contract should state the rounding rule explicitly. Similarly, preserving text bytes and requesting Unicode normalization are different operations ([Unicode normalization](https://www.unicode.org/reports/tr15/)). The [language test notes](../research_notes/Testing%20native%20EWZ%20applications/semantics.md) give more vectors and binding-specific cases.

## Pixels and samples can pass while devices fail

The [2,000-byte fixture](../../src/lab/media.rs) gives each language work that the shared window cannot do on its behalf. Its first 16 bytes contain `Wiz Å雪🧭` in UTF-8 and zero padding. The next 1,024 bytes hold a 16 by 16 RGBA image with every alpha value from 0 to 255. Each language multiplies every color channel by alpha, adds 127 and divides by 255, discarding the fractional part. Pixel 128 must change from `(0, 136, 127, 128)` to `(0, 68, 64, 128)`. The last 960 bytes hold 480 signed 16-bit little-endian mono samples, equivalent to 10 ms at 48 kHz. At half gain, −32768, 32767, −1 and 1 must become −16384, 16383, 0 and 0. A 1,999-byte input must exit with status 2 and leave no output file.

This check covers byte transport, arithmetic and binary I/O. For graphics, the next experiment should use an independently encoded image and compare decoded pixels in the declared color space. PNG stores color separately from opacity, while a renderer can expect premultiplied channels ([PNG specification](https://www.w3.org/TR/png-3/), [compositing model](https://www.w3.org/TR/compositing-1/)). Feed a known-good buffer into the renderer independently, then deliberately swap two channels to confirm the comparison detects the defect. Across devices, compare stable color patches and control geometry separately from antialiased glyphs. Record the maximum channel error, its location and the fraction of pixels outside a tolerance calibrated for that backend.

The [window test](../../scripts/check_lab_window.py) compares the eight implementations on one virtual display. All use the same [Rust window](../../src/lab/window.rs). A renderer that always shows the wrong number could still produce identical screenshots across languages. Add an independent assertion for the displayed number, accessible value and saved value after each action. Then exercise a real desktop, including changes in scale and focus, with each supported OS accessibility service ([Windows UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/ui-automation-specification), [macOS accessibility](https://developer.apple.com/library/archive/documentation/Accessibility/Conceptual/AccessibilityMacOSX/OSXAXmodel.html), [AT-SPI](https://docs.gtk.org/atspi2/class.Accessible.html)).

For sound, use separate left and right impulses, a muted channel and a fixed stereo waveform. At 48 kHz, 100 ms of stereo 16-bit PCM contains 4,800 frames and 19,200 bytes ([PCM layout](https://learn.microsoft.com/en-us/windows/win32/api/mmeapi/ns-mmeapi-waveformatex)). Compare offline samples exactly. Then capture only the fixture stream in an isolated audio session and count gaps, missed callbacks and underruns. Reserve low-volume playback and controlled hardware loopback for physical QA. A virtual display and an in-memory waveform establish neither GPU behavior nor audible output. The [media test notes](../research_notes/Testing%20native%20EWZ%20applications/media.md) cover device switching, resampling, input methods and recovery.

## A release needs an independent application

The next experiment should use a command and a desktop app written independently of Tally. Keep one expected-output file authored separately from each implementation. Run the program directly with the same toolchain, then through EWZ. If both disagree with the expected output, investigate the fixture and application. If only EWZ fails, compare the selected compiler, flags, environment, paths and SDK calls. Keep the smallest failing input and first divergent byte or event.

Repeat on clean standard-user accounts with only the approved compiler, SDK and dependencies provisioned. Block network access during the offline run. Verify missing tools, refusal, cancellation and rollback. A compiler can run project-supplied code during a build ([Cargo build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html)). Keep approval, signing material and cache publication outside the build worker. A package signature authenticates input. The generated program still faces local OS policy. Check process architecture and translation using [Windows process information](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2), [Apple's Rosetta guidance](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment) and [Linux binary handlers](https://docs.kernel.org/admin-guide/binfmt-misc.html). Mark uncertain translation status as unverified.

Save a result for each combination of fixture, language, OS version, CPU, capability and execution mode. Keep the input digest, compiler and SDK identities, output architecture, observed process, expected and actual results, elapsed time and evidence link. Use separate outcomes for pass, failure, blocked, untested and unsupported. A missing required result blocks that particular claim. A shared integrity failure or data loss blocks release. Expand beyond these six desktop targets only when each new system has its own passing evidence.

For speed comparisons, start with 30 interleaved repetitions per condition, preserve raw samples and repeat noisy results. Record the median and 95th percentile, sample count, peak memory, CPU time, disk use and transferred bytes. Measure energy on physical hardware with display brightness and power policy fixed. Publish a ranking only for a named workload with comparable outputs and quality settings. The [earlier startup comparison](../launch.md) excluded full package verification and cannot rank this source workflow. The [release qualification notes](../research_notes/Testing%20native%20EWZ%20applications/qualification.md) explain what to retain for each release.

## Conclusion

The most informative next milestone is a clean offline launch of an unfamiliar app by a user who has no developer environment beyond the approved ExeWiz tools. If that works on all six systems, a new language binding can earn support by passing the same contract. If it fails, the first divergent result will show whether the missing work belongs in the compiler adapter, the shared SDK, the launcher or the device integration.
