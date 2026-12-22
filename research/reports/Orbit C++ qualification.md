# Orbit Lab · C++ qualification goal

Use this as the working brief for the first complete ExeWiz language. Start with the [independent project](../../tests/orbit/README.md), the [83 required cases](EWZ%20platform%20qualification.md) and the [mobile build study](Native%20mobile%20builds.md).

## Copy this goal into a new session

> Finish C++ first. Deliver one ordinary, multi-file Orbit Lab application and one reproducible source EWZ that builds into native applications on Linux, Windows, macOS, Android and iOS. Use the same reviewed package bytes everywhere. Prove that the app behaves correctly with its standard toolchain before using ExeWiz. Keep the application independent of the packager, runner, SDK and test infrastructure.
>
> Turn Orbit Lab into the reference test for every later language. Implement all 83 catalog cases and their required subtests. Make each failure reproducible. Give users a Run all tests button, progress, cancellation, per-case results and exportable evidence. Provide the same safe checks through unattended automation. Separate what the application did, what the runner did and what a person verified on a device.
>
> Work on Linux, Windows and Android first. Preserve the macOS and iOS targets and leave them open until an appropriate Mac and iPhone are available. Never infer support from a cross-compile, simulator, another CPU or another language. Keep every failure, skip and missing prerequisite visible.
>
> For each target, compare a clean conventional build with a clean build from the EWZ. Inspect the machine code. Launch and interact with both. Test corrupted inputs, interrupted builds, installation, upgrades, recovery and removal. Prove the tests can detect known wrong behavior. Fix the cause and rerun the failing case and related suite. Archive the source, digests, exact commands, environment, timings, screenshots, logs and expected versus actual outputs. Stop expanding the language list until the C++ reference passes the full release criteria below. Then reuse its behavior, vectors and evidence contract for independent implementations.

## Starting point

The first version of the button checked **model, timing, shape and image** over one six-second cycle. Those are four smoke checks. They do not establish that four catalog rows are complete. The previous Tally and Suite samples exercise an SDK and a shared renderer. Keep those results separate from the independent app.

The first Linux x64 comparison used source digest `a92e8390307c6c480f88f07487039fad1a9ca32f547898ae5dd18da79d29b34c`. Both 48-file inventories matched and the two native executables had the same SHA-256, `d227de0797c39e84201b253e2268cd7b9e17e7a4db727e9e319e64ed839dda78`. Mesa llvmpipe rendered both runs. A screenshot near 2% morph showed jagged cube edges even though all four smoke checks passed. Make that a regression test. The [current digest](../../tests/orbit.sha256) will change as the application evolves.

## Recorded comparisons

The first complete catalog export came from commit `3ed9b46e0a18e53d95b38fc87a92c65289104ae6`. The EWZ contained 68 project files and its SHA-256 was `2994d802a1266157fe1ada3a929603d0204822de9775a7f73529eaee77d929ed`. Keep that digest with this record when the current source changes.

In [run 50905983914](https://github.com/BatchRouter/ExeWiz/actions/runs/50905983914), both ordinary and packaged builds passed the four smoke checks on Linux x64 and ARM64, Windows x64 and ARM64, and an Android x86-64 emulator. Each pair returned the same 83 case IDs in order, with **27 passed, 3 blocked and 53 pending**. The blockers were L09, S06 and S07. Each job produced the same source EWZ. The downloaded desktop binaries had executable entry points in matching ELF or PE images. The Android package contained ARM64 and x86-64 ELF libraries. Only the emulator ran the Android code.

On a separate Linux x64 machine the two executables had SHA-256 `1e1d76e69dbb2a72e420112c924d71282242637867309c1c7050897b04634363`. The desktop ran both with an Intel HD Graphics 620 and Mesa 25.2.8. Each measurement covers one six-second animation with seed 42. The small difference does not establish a performance advantage.

| Launch | Frames | Frames/s | Median interval | 95th percentile |
| --- | ---: | ---: | ---: | ---: |
| Ordinary executable | 358 | 59.63 | 16.67 ms | 17.51 ms |
| Reviewed EWZ with cached executable | 359 | 59.79 | 16.67 ms | 17.23 ms |

Two earlier Android emulator runs, [50901909326](https://github.com/BatchRouter/ExeWiz/actions/runs/50901909326) and [50903618154](https://github.com/BatchRouter/ExeWiz/actions/runs/50903618154), returned three of four smoke checks. The shape samples were empty. Explicit vertex and index buffers and corrected drawing order restored the samples in [50904780032](https://github.com/BatchRouter/ExeWiz/actions/runs/50904780032). Keep the failed images alongside the corrected ones. A smoke pass alone still cannot detect a jagged face. The desktop regression now compares the cube and sphere to reference silhouettes and requires a deliberately damaged seam to fail.

Use `tests/build/C++/runs/3ed9b46e0a/` in the local archive. Each hosted target has `direct/` and `packaged/` reports, plus `comparison.md`. The Intel trials are in `linux-x64-intel/`. The build controls, process controls and app reports stay separate. A hosted comparison or a local check contributes observations to the review below. Neither grants a release pass.

### Storage, transport and GPU checks

The [next comparison](https://github.com/BatchRouter/ExeWiz/actions/runs/50907678905) used revision `ef128b09beba6b0791d08e16ed44cd891be8b1ae` and digest `5731d330289da68f12b94277d1d17f776370cc0fb45e672906eb5f9d6f3dc8a6`. There were no failed or cancelled rows. The counts below match for both builds in each environment.

| Environment | Passed | Blocked | Pending | What accounts for the difference |
| --- | ---: | ---: | ---: | --- |
| Local Linux x64, Intel HD 620 | 33 | 10 | 40 | G07 matched all 18,432 pixels. Disabling clipping changed 2,304 pixels. |
| Hosted Linux x64 and ARM64, each | 32 | 11 | 40 | The software renderer left physical GPU confirmation open. |
| Hosted Windows x64 and ARM64, each | 30 | 13 | 40 | N09 also lacked compression support and N10 lacked Windows IPC coverage. |
| Android x86-64 emulator | 30 | 9 | 44 | The four new desktop graphics checks had no Android implementation. |

A partial result can include useful measurements. For example, the C++ HTTP client rejected bad input from a controlled peer. That run used Python at both ends of the TLS connection, so its native N07 result remains blocked. Use [the transport controls](../../scripts/orbit_transport.py) with the built `orbit_transport_test` executable to reproduce the peer tests.

### Visible replay and failure detection

Revision `a8225f627eb18b5dea18ddef733c5f15b4259470` added `--watch`. It runs the catalog, selects the first failed case or the GPU result and leaves the application open. The 77-file source package has SHA-256 `8dd7fcb73774d4fd364ba5af13d215ad4be000548a912e140d87971d5363080e`. Both Linux x64 builds produced executable SHA-256 `7b547eee061ae7593bc361f5566e748edf285618f21aa330da4bc63186426afa`. They reported 33 passes, 10 blocked and 40 pending on the Intel GPU. The ordinary and packaged full runs measured 59.56 and 59.83 frames per second respectively.

A separate software-rendered trial used the same executable with reversed normals in the fragment shader. G02 and G07 failed. Watch mode highlighted G02 and exported the failing results. Restoring the original shader restored the correct silhouette and lighting checks. Only the physical GPU trial could pass G07.

The external P05 check verified binary input, exact output, EOF, invalid records, error messages, interrupt handling and refusal to write binary data to a terminal on Linux. The in-app P05 row stays pending because a process cannot independently observe its own caller. Keep the two records separate. The [hosted job](https://github.com/BatchRouter/ExeWiz/actions/runs/50908805408) uses the same package digest.

### P05 with an installed executable

A source recipe normally builds and runs inside a temporary project tree. Relative paths refer to that tree and files there disappear on exit. For a previously built application that finds its assets beside its executable, the operator can supply a separate local recipe with an empty `build` array, an absolute executable in `run` and the executable's SHA-256 in `installed_sha256`. Keep the recipe and installation in a trusted directory. Validate the build against the package separately. A digest alone cannot establish that relationship or protect a writable installation from races.

The runner checks the source package and the installed executable before launch. It preserves the caller's working directory and standard streams without extracting another copy of the project. On Unix the app replaces the runner process. On Windows the runner waits for its child and propagates the exit code. This option leaves the default build recipe unchanged.

Run the [terminal driver](../../scripts/orbit_terminal.py) after both desktop builds and the installer trials. Supply the same runner to both drivers.

```sh
python3 -B scripts/orbit_terminal.py orbit-results --ewiz /absolute/path/to/ewiz
```

Compare plain and EWZ launches of both binaries. Require a relative Unicode input path, exact output in the caller's directory, a surviving report inside an existing subdirectory, CRLF and LF counters, complete binary records, four malformed records, EOF and exact stdout, stderr and status. A real terminal connected to either binary stream must cause a refusal. Linux sends Ctrl+C through a private foreground pseudo-terminal. Windows creates a private console and checks [its attached processes](https://learn.microsoft.com/en-us/windows/console/getconsoleprocesslist) before generating [Ctrl+C](https://learn.microsoft.com/en-us/windows/console/generateconsolectrlevent). Require the test processes to exit. The controller records P05 separately from the application's pending row.

### P01 and P02 desktop processes

The separate [desktop counter commands](../../tests/orbit/desktop/README.md#exercise-the-process-interface) run in the native executable. Check both cases through Run all tests, a single-case launch and the full unattended run. P01 must reject an unknown action after a valid increment, return 2, emit no bytes and preserve the private tally. P02 requires four live counters before sending any updates. Read replies in reverse order, compare exact bytes and require all twelve processes to exit normally. The 15-second deadline covers the entire group of twelve. Run the same case with one scheduler worker to confirm that the concurrent processes inside a test still overlap. Keep the two rows open on mobile until the platform has independent evidence.

The desktop CTest target `orbit_children_test` invokes a faulty counter executable. It emits data on an invalid command, sends a wrong value in a concurrent batch and stalls one reader during cancellation. Require all three faults to be detected. On POSIX, the final nonblocking wait must find no remaining children. Windows uses [an explicit handle list](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute) with [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw). Linux uses [posix_spawn](https://man7.org/linux/man-pages/man3/posix_spawn.3.html) with local socket pairs.

Keep `children.json` for each desktop build. The independent Python client holds four counters open, reads the starting counts before any requests, verifies distinct live process IDs, and sends a second set of commands including CRLF. Six invalid requests cover the ordinary command, a bad streamed action after a valid one, missing LF, embedded zero, excessive length and an empty command. Check exit, stdout, stderr, profile bytes and the executable digest. The driver also records an independent set of twelve one-shot counts on Linux.

### N07 native HTTPS verification

Desktop and Android use [Mbed TLS 3.6.8](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-3.6.8). Check the upstream maintenance window before release. The C++ worker generates a local trust anchor, an unrelated authority and short-lived in-memory keys. It connects to loopback with verification required. The server certificate has a DNS SAN and an IP SAN. Its common name deliberately matches the wrong DNS name. Each valid session must deliver the expected HTTP bytes. A generic handshake error or timeout fails the test, even when rejection is expected.

Repeat against a Python server using `python3 -B scripts/orbit_transport.py build/orbit_transport_test --output checks.json` with the cryptography package installed. Use a fresh output path. The Python and C++ clients each test ewz.test and 127.0.0.1 against the same temporary certificates. Check for two accepted requests and zero HTTP requests across the six rejected sessions per client. The process receives only the public CA certificate on standard input. The Python server deletes the temporary key file immediately after loading it. No DNS, system trust changes or public services are needed during the test.

Both builds save independent results in `tls.json` on desktop and Android. Set `ORBIT_REQUIRE_TLS_PEER=1` to fail when the Python certificate generator is missing. Keep a missing peer result visible even if the native case passes.

On the disposable Android emulator, run the installed debug APK against the same Python server. The debug probe reaches the host through the [Android Emulator loopback alias](https://developer.android.com/studio/run/emulator-networking-address) at `10.0.2.2`. The server binds to `127.0.0.1` on a fresh port for each handshake. ADB carries the instrumentation command and verdict. The [first forwarding trial](https://github.com/BatchRouter/ExeWiz/actions/runs/50953081831) lost its ADB daemon after one verified exchange and remains incomplete. Only the public CA certificate crosses the debug bridge. Retain the eight `https-*.log` files per build. Check the process ID, port, identity, verdict and ABI against each row. Pin the instrumentation APK, app APK and native library by SHA-256. A physical phone and a signed production build still need separate tests.

### G09 image formats

Use six fixtures with known pixel values. Compare each decoded byte in the application, including RGB under zero alpha. Check the [PNG title and sRGB rendering intent](https://www.w3.org/TR/png-3/), padded bottom-up BMP and [top-down BMP with alpha masks](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/ns-wingdi-bitmapv4header), two [GIF frames](https://www.w3.org/Graphics/GIF/spec-gif89a.txt) with 50 and 90 ms delays, and both [QOI color tags](https://qoiformat.org/qoi-specification.pdf). The QOI tags describe the samples and must leave the bytes unchanged.

Orbit accepts a narrow texture subset. Reject unsupported metadata such as embedded PNG ICC profiles and animation chunks. The test makes no claim about ICC transformations. Enforce an 8 MiB input budget, dimensions up to 4,096 per side, at most 16 frames and 1,048,576 total canvas pixels across frames. The 466 negative trials include every strict prefix of each fixture and oversized declarations. The desktop boundary test decodes all four formats at the pixel limit and deliberately changes one byte in each of the six results.

Use `--images` with `scripts/compare_orbit_hosts.py` for runs with this contract. The verifier derives pixel signatures from independent RGBA literals and checks the metadata, timing and rejection count in serial and parallel exports from both builds. A single correct image or a pass label alone cannot satisfy G09.

#### Concurrent decoding on Linux

The [thread driver](../../scripts/diagnostics/image_threads.cpp) uses the C++ decoder from the Android build without opening a graphics context. Build it on Linux with Clang and ThreadSanitizer. Set `headers` to the verified raylib 6.2 headers from the desktop CMake build. Set `root` first to the ordinary project and then to a verified copy unpacked from the same source EWZ. Run each build in a new directory and retain both outputs.

```sh
root=tests/orbit
headers=build/_deps/raylib-src/src/external
dest=$(mktemp -d)
clang++ -std=c++17 -O0 -g1 -fno-omit-frame-pointer -pthread -fsanitize=thread \
  -I"$root/core" -isystem "$headers" "$root/core/image_info.cpp" \
  "$root/core/image_cases.cpp" "$root/android/app/src/main/cpp/images.cpp" \
  scripts/diagnostics/image_threads.cpp -o "$dest/decoder"
TSAN_OPTIONS=halt_on_error=1 timeout 180 "$dest/decoder"
```

Each thread waits until its peers are ready and runs 16 independent G09 checks. Expect 16, 32, 64 and 128 matching reports with one, two, four and eight threads respectively. Compare each set with a serial run and check that both source paths print the same signatures. Retain timeouts and sanitizer diagnostics. Eight threads can run on fewer than eight cores. This exercise tests reentrancy on the host. Android still requires a separate application run.

### Uncapped desktop rendering

Revision `74eee4b29a` used source EWZ `8b83b4b89fe8dfa48bd1f22160b2e1255e62272e7d36a2e82c3c1bdeed968499`. On Linux x64 the two clean builds produced identical ELF executables. The six-second smoke trials on the Intel HD 620 measured 3,058 frames at 509.45 FPS for the ordinary build and 3,097 at 516.15 FPS for the EWZ build. A separate interactive launch reached 263.77 FPS while an older preview was open. Load varied between runs. These samples establish that the 60 FPS timer was removed. They cannot establish a speed advantage for either build.

The [hosted comparison](https://github.com/BatchRouter/ExeWiz/actions/runs/50914047693) uses software rendering. Keep its timings separate from the local Intel measurements. The local archive under `tests/build/C++/runs/74eee4b29a/` contains the frame intervals, the independent calculation in `frame-study.py` and the private-display input traces. The failed mid-cycle export is under `runs/6f9827dc26/early-export/`.

### Parallel execution across languages

For every language, run the same seed with one scheduler worker and with the ordinary runtime’s supported concurrency. Compare case IDs, statuses and deterministic output. Record thread or process counts, completed work, wall time and CPU time separately. A high count of tasks in progress can include time spent waiting. Check CPU usage independently before claiming that several cores worked at the same time.

Use threads for C++ with thread-local test data. Keep window events and graphics commands on the owner thread. For a runtime that serializes CPU work, test its normal worker processes or isolates when available. Record a single-worker baseline when parallel CPU execution is unsupported. Async I/O needs its own measurements. Keep tests that explicitly require multiple producers or peers intact even for the serial scheduler.

The C++ P08 workload runs 32 seeded allocation, recursive sum and sort batches. Repeat under a one-CPU affinity restriction. In a separate build, corrupt one element after shuffling and verify that P08 fails. Collect sanitizer results separately from timing measurements. The app leaves the broader P08 release case open for external evidence. See [desktop commands](../../tests/orbit/desktop/README.md#parallel-tests).

On Linux, run the [worker checks](../../scripts/verify_orbit_workers.py) against both native binaries. Use a fresh output directory for each run.

```sh
python3 -B scripts/verify_orbit_workers.py orbit-results/direct/app/orbit orbit-results/direct-workers
python3 -B scripts/verify_orbit_workers.py orbit-results/packaged/app/orbit orbit-results/packaged-workers
```

The driver requests each worker count from one through eight and checks the actual limit against the CPUs available to the process. It also restricts the child to the last available CPU, then to the first and last CPUs together when possible. These trials use the smallest and largest unsigned 32-bit seeds. Invalid and repeated worker options must return usage error 2 without creating a report. A successful workload still returns 3 while P08 needs independent evidence. The timing includes launch overhead. Use repeated paired measurements for performance comparisons.

### N08 and N11 on an isolated Linux network

Run `python3 scripts/verify_orbit_netns.py orbit-results new-network-evidence` from the repository root with a trusted desktop comparison. Use a regular account with user and network namespaces, iproute2, netem, nftables and strace. Append `--verify` to check the saved evidence without launching the applications. Each build gets a separate namespace containing only loopback. The driver requires a different network namespace, a private user mapping and an initially inactive interface before changing anything.

Check the disabled interface, bring it up, add 2 ms of delay and a 128 kbit/s rate limit, drop every packet, then restore delivery. Expect a single POST, two attempts for the retryable GET, one cancelled request and two attempts at the retry limit. Require the three-second deadline and a kernel drop count during total loss. Reject a local TCP connection, check the firewall counter, remove the rule and require a new 407 challenge before the synthetic proxy credential is sent. Keep the system calls, raw case reports, commands, timings and counters. The two forced failures establish that Orbit detects the faults. Keep the app's original blocked results. A private Linux loopback test cannot establish device-wide policy or wireless handover behavior.

### N09 HTTP and compressed responses

Run the same two-origin exchange in the application and against the independent loopback peer. Require a redirect that strips credentials, a second page reached by a link, chunked input, an interrupted five-byte download resumed with a range request, a redirect limit, an eight-byte upload limit and a 429 response with the expected retry delay. The peer changes the chunk boundaries and sends a stored deflate block. The Windows application links the pinned zlib 1.4 archive and ships the notice with its assets. Linux and macOS can also exercise that build with `-DORBIT_BUNDLED_ZLIB=ON`.

Accept one complete zlib stream with at most 64 encoded bytes and exactly five decoded bytes spelling `hello`. Check the consumed input as well as the decoded value. The earlier decoder accepted a correct stream followed by an extra byte. The independent peer supplies eleven incorrect responses covering a redirect, link, oversized chunk, range, retry delay, encoded size, checksum, truncated stream, trailing byte, expanded output and wrong content. Require each failure reason and repeat the valid exchange after those controls. Keep the results and both executable digests in `http.json` for each desktop build. The Android emulator runs the application exchange. Its result does not cover the separate desktop peer.

### P08 queue pressure and cleanup

The C++ reference uses a one-slot queue for P08.2. The consumer observes four simultaneous waiters before draining. The producer that filled the slot is waiting to publish its second ticket. Cancelling that producer before releasing the slot gives a deterministic result of 1 + 3 × 256 = 769 deliveries. Require the exact accepted set, one acknowledgement per ticket, per-producer order and agreement with the atomic publication count. The consumer calls back into the queue after releasing its lock. Keep these transfers separate from the timed CPU batches.

The desktop test warms up all five paths before measuring P08.3. Repeat each path 100 times in one process. Stop the whole run at receipt eight, throw from the receiver at that point and return a wrong receipt in three separate trials. Require the specific error, no ninth callback and successful recovery. Check the private scratch directory and open descriptor or handle count after each drain. Keep the verbose CTest result in `mailbox.log` for each build. Resource counts alone cannot rule out memory leaks or races. Run the same tests under separate thread and memory sanitizer builds and retain their logs.

When comparing P08-only launches, report separate median batch time, queue time and total process time. With one available CPU the fixed producer count still exercises scheduling and backpressure. Record the actual CPU mask. Never interpret four waiting producers as four cores doing useful work.

### Physical cores and sibling threads

On Linux, use the [CPU topology test](../../scripts/verify_orbit_topology.py) with trusted local builds and a new output directory.

```sh
python3 -B scripts/verify_orbit_topology.py orbit-results orbit-topology
```

The test reads the process affinity mask and the package and core IDs that Linux reports. It compares one logical CPU, two siblings on one core, two separate cores and the full mask. Missing combinations appear under `unavailable`. Check for virtualization before treating this as physical hardware evidence. The test rotates the order, alternates the builds, discards one warm-up per combination and keeps 12 trials per build and mask. Review the saved commands, CPU and wall times, load averages and peak tasks. Machine load and power policy can reverse the order of the medians. A peak task count proves overlap in the application, while sustained process CPU time above elapsed wall time gives evidence of parallel CPU execution.

### Parallel terminal sessions on Linux

Run the [terminal worker check](../../scripts/verify_orbit_tui_workers.py) against both trusted applications. Give each trial its own terminal, profile and output directory. Apply the affinity mask only to the child process. The driver runs up to four sessions at a time and records their overlap separately from the worker count inside Orbit.

```sh
python3 -B scripts/verify_orbit_tui_workers.py orbit-results/direct/app/orbit orbit-results/packaged/app/orbit orbit-results/tui-workers
```

Append `--verify` to replay the saved reports without launching either application. The session must survive cancellation, complete a new run, export all 83 rows and restore the terminal after an abrupt exit. Compare each result across available CPU masks and builds. P03 must sleep at least 20,000 microseconds. N04 must time out in 50 to 1,999 milliseconds and receive the next byte. Check P08 against the mask, completed batch count and both queue totals. Compare the remaining output exactly. Overlap between sessions measures concurrent test activity. Use the separate CPU and wall times below to judge CPU utilization.

### Repeated desktop CPU trials

Use the [CPU driver](../../scripts/orbit_scaling.py) with the [high-resolution performance counter](https://docs.python.org/3.12/library/time.html#time.perf_counter_ns). In [run 50966468105](https://github.com/BatchRouter/ExeWiz/actions/runs/50966468105), Windows x64 reported only seven distinct outer durations over 36 trials. The driver measured 16 ms around 24.137 ms of application work. Keep the failed measurement. Record the clock implementation and resolution on fresh runs and reject any outer interval shorter than the work it contains. The process CPU counter has its own resolution, so compare totals over multiple trials.

On a trusted local Linux or Windows build, run `python3 -B scripts/orbit_scaling.py orbit-results`. Each round runs the ordinary and EWZ executables with seed 42, first with one worker and then with automatic scheduling or vice versa. The order alternates across rounds. Retain the warm-up but exclude it from the eight measured rounds. For each of the four combinations, report median launch-to-exit time and divide total child CPU time by total elapsed time. The driver reads user and kernel time from [GetProcessTimes](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes) on Windows and [child resource use](https://docs.python.org/3/library/resource.html#resource.RUSAGE_CHILDREN) on Linux. It launches one child at a time.

A ratio well above one across repeated trials indicates execution on multiple logical CPUs. Compare elapsed times separately to measure the benefit. Host contention and coarse CPU accounting can distort short trials. Keep slower results, including trials where several workers were active but the process used less than one CPU on average. These measurements cover P08 alone. They do not predict frame rate, performance on another machine or a release pass.

## Definition of a full pass

- [ ] Keep one reviewed source revision and one source EWZ per language. Freeze the runner revision, compiler and SDK versions, flags, dependency hashes, fixtures, random seeds, tolerances and performance budgets before measuring. A changed input starts a new candidate.
- [ ] Cover all eight target rows below. Each row has a minimum-supported and a current-OS run. Record exact versions before qualifying a release. This gives 16 environments and 1,328 case decisions per candidate. Record the direct and EWZ observations together for each decision.
- [ ] All 83 decisions must pass in every required environment. A missing test, failure, crash, timeout, unverified claim, unavailable permission, untested device or unexplained difference leaves the goal open. Retain the original failed run after a fix.
- [ ] A platform restriction needs a documented, reviewed expectation and a real test of the supported behavior or rejection. For example, on iOS test the signed install route and a clear refusal to load arbitrary executable content. Do not equate that result with a working desktop terminal. Label every such difference in the release notes. An exclusion cannot silently count as a pass.
- [ ] Rebuild and replay the candidate on a separate clean machine. Verify the signed release artifacts, documented user launch paths, recovery and removal. Require review of actual evidence, including screenshots and accessibility, before publishing. A green report-format check alone cannot qualify software.

| Target | Required release evidence | Order |
| --- | --- | --- |
| Linux x64 and ARM64 | ELF, native process, graphical desktop, terminal, installer and clean removal on each CPU | Now |
| Windows x64 and ARM64 | PE, matching process and modules, Explorer and terminal launch, signing and uninstall on each CPU | Now |
| Android ARM64 | Signed APK, native ARM64 library loaded on a phone, touch, lifecycle and install/update/removal | Now |
| macOS x64 and ARM64 | Mach-O and running slice, Finder and terminal launch, signing, Gatekeeper and removal on each CPU | Later on Mac |
| iOS ARM64 | Signed, provisioned device app, actual iPhone launch, Metal readback, lifecycle, upgrade and removal | Later on Mac and iPhone |

A Linux VM or Windows cloud runner can verify native CPU behavior. Mark the graphics driver and device type separately. Software graphics, an Android x86-64 emulator and Apple Simulator are valuable early checks. None establishes physical device, graphics, battery or thermal performance. Keep simulator results outside the release count. A single Mac does not prove both Mac architectures.

## Application contract

- [ ] Keep the C++ project buildable after copying it out of this repository. Use a standard CMake project, Gradle with the Android NDK and an Xcode project. The common C++ core owns state, calculations, timing and verdicts. Native host code supplies windowing, touch, accessibility, graphics and lifecycle. No application code may detect ExeWiz, use a test-only renderer or return canned answers.
- [ ] On desktop, double-clicking opens the application window. Running its EWZ from a terminal accepts arguments, displays diagnostics and propagates exit status. Test both a fresh build and a verified cache hit. On phones the EWZ feeds the build system. The operating system installs the signed application. Keep keys, build commands and private paths outside the source package.
- [ ] Use a resizable desktop window and a responsive phone layout. Preserve the Orbit Lab heading, shader viewport, tally, moving image, live metrics and Run all tests control. Provide sections for Overview, Graphics, Media, Logic, Storage, Network, System, Input and Results. Every check has a stable ID, purpose, expected value, observed value, elapsed time, implementation owner and a link to evidence.
- [ ] Keep the animation and input responsive during tests. Support per-case reruns, filtering, progress, cancel, keyboard and touch, screen readers and reduced motion. Show pass, fail, blocked, skipped and pending counts against the entire catalog. Display smoke results separately. Never show a completed full suite when only implemented checks ran.
- [ ] Make unattended runs use the same code as interactive tests. Define `--check` as the existing smoke mode. Add `--suite full`, `--case ID`, `--seed`, `--report` and an artifact directory. Provide equivalent mobile launch options. Export JSON, readable Markdown, logs, screenshots and raw measurements. Use exit 0 only for the requested complete pass, 1 for failed checks and 2 for invalid usage. Give incomplete, cancelled and timed-out runs distinct documented nonzero exits.
- [ ] Run safe local checks by default. Use synthetic data, private profiles and temporary directories. Do not touch personal files or production endpoints. Request consent for sensors, real media and external services. Use disposable environments for destructive or destructive-failure simulations. Refusal must be safe and visible.

### N01 and N05 under concurrent load

In [run 50980571067](https://github.com/BatchRouter/ExeWiz/actions/runs/50980571067), Windows ARM64 reported `IPv6 ::1: Half-close socket error 10057` in the packaged four-worker catalog. The direct serial and four-worker catalogs passed. Both executables had SHA-256 `80f74b5cc58d9a3afc240f4667ebcf827fee74ddfb88b8046ca9a7c177462964`. The client had already read both replies and sent the deliberately incomplete frame. [Winsock shutdown](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-shutdown) reported that the socket was disconnected. The reason remains open. Keep the failing record even if later runs pass.

[Run 50982360180](https://github.com/BatchRouter/ExeWiz/actions/runs/50982360180) reproduced the same error with the same executable. Its Windows ARM64 job passed 320 exchanges inside the standalone network process and all 32 independent application launches. Keep the full application in the test. That comparison used three automatic runs per Windows build with separate screenshots and reports. Require matching outcomes across runs and against the serial baseline.

The original truncation check accepted EOF at any point in the frame, including after incorrect data. In separate test copies, change the length from 3 to 4, replace the two bytes AB with XY, supply the third byte, or corrupt the reverse reply. Each change must fail. Check the length and AB before shutting down the client’s send stream. Require EOF precisely where byte three belongs, then send a framed reply from the server and read it on the client. Never reinterpret a shutdown error as EOF.

[Run 50984578750](https://github.com/BatchRouter/ExeWiz/actions/runs/50984578750) confirmed receipt of the partial frame before the same Windows ARM64 shutdown error. The third packaged run failed after two passes. The full catalog now saves six parallel reports and a serial baseline per Windows build before checking the outcomes. A single failure still fails the comparison.

The C++ socket factory initializes Winsock once in the process. Earlier builds paired [WSAStartup](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsastartup) with [WSACleanup](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-wsacleanup) inside each check. Those calls are reference counted, so overlapping calls alone do not prove a teardown race. Start the stress test with concurrent checks, let their workers finish, then open a fresh IPv6 socket without starting another session. Keep the original error number on a failed shutdown and record the peer lookup and pending socket error. A successful new run cannot identify the original cause by itself.

Run both checks from the repository root with trusted desktop outputs. Use a fresh results directory for each build pair.

```sh
cmake -S scripts/loopback -B loopback-build -DCMAKE_BUILD_TYPE=Release
cmake --build loopback-build --config Release --parallel 2
ctest --test-dir loopback-build -C Release -V --output-log orbit-results/loopback-stress.log
python3 -B scripts/orbit_loopback.py orbit-results
```

The C++ test links the ordinary network code into one process. It alternates IPv4 and IPv6 for 64 exchanges per worker, first with one worker and then with up to four. The second test launches both complete applications in separate processes, up to four at once. Check all 32 reports in `orbit-results/loopback/` for the expected peer, binary payload, reply order and rejection of the partial frame. A blocked address family leaves this check incomplete. Preserve failures, case IDs, seeds, exit codes and stderr. Neither check can establish a root cause from a successful rerun.

### N10 on local sockets and Windows named pipes

Use the same five bytes on each operating system. The big-endian prefix `00 03` announces a three-byte payload `41 00 ff`. Read one byte at a time and require EOF immediately after the payload. On Unix, use a socket pair. On Windows, create one inbound [named pipe](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createnamedpipew) per process and worker thread, reject remote clients and close the writer before checking EOF. A client can connect [before the server calls ConnectNamedPipe](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-connectnamedpipe). Treat an empty, still-open pipe as an incomplete test.

Run `orbit_ipc_test` in each ordinary and packaged desktop build. Keep `ipc.log` with its 128 exchanges, eight rejection checks and successful recovery. The [desktop driver](../../scripts/orbit.py) also runs a Python WebSocket peer against the native transport client. Require a correct fragmented exchange and rejection of an invalid continuation. Verify the client and application digests in `streaming.json`, then compare the platform-specific IPC observation in the serial and parallel application reports. These checks cover local OS channels within a process. The separate child process tests cover communication across process boundaries.

## Offline build after provisioning

The [offline driver](../../scripts/verify_orbit_offline.py) uses a clean export of the current commit. It requires Linux, Python 3.12 or later, util-linux user and network namespaces, an installed C++17 toolchain and the normal desktop development packages. Supply the original raylib, SQLite and Mbed TLS archives pinned by `desktop/CMakeLists.txt`, `core/sqlite.cmake` and `core/tls.cmake`. The driver checks all three SHA-256 values before opening any archive. It refuses to build if the network namespace did not change or an interface besides loopback is visible.

```sh
python3 -B scripts/verify_orbit_offline.py --ewiz "$EWIZ" \
  --raylib "$RAYLIB_ARCHIVE" --sqlite "$SQLITE_ARCHIVE" --mbedtls "$MBEDTLS_ARCHIVE" --output "$NEW_OUTPUT"
```

Check `inputs.json`, `source.json`, `offline.log` and `comparison.json`. Both CMake builds start with empty build trees and FetchContent downloads disabled. Each must produce a host-native executable, pass the storage and faulty-child tests, return 42 for the tally control and report matching S10 results. Require B09, B10, P01 and P02 to pass along with the independent streaming counter checks. Keep the results of the disconnected build separate from live TLS handshake evidence. This test assumes an installed compiler. Clean-machine bootstrap, graphical behavior, other targets and first-time provisioning require separate evidence.

## P06 terminal interface

Use the P05 terminal driver on the ordinary executable and the rebuild, with each launched directly and through the reviewed package. Each desktop build saves a separate `terminal/tui.json`. Check the package, application and runner digests before replay. The controller must own a private PTY or a fresh Windows console with no other clients.

Require exactly 83 ordered case names on redirection. In a 76-column, 14-row terminal, navigate with both arrows and keys. Move to the final entry, shrink to 24 columns and four rows, move back one case and expand. The selection must survive. Cancel a busy run, restart, export and compare all statuses with the other launch. Require graphics to remain unverified without a window. Check color on the selected row, suppress it in a second session with `NO_COLOR`, and force that application to exit. Compare the original and final terminal settings in both sessions. On POSIX, replay the captured escape sequences and require the alternate screen to close. On Windows, read screen characters, attributes, cursor and console modes from the private console.

Keep P06 pending within the app. A successful export cannot prove what happened to a terminal after the exporting process died. The terminal evidence describes a desktop environment only.

## S06 filesystem behavior

Run the ordinary and packaged applications with `--suite full --case S06 --report files.json` on each desktop. Keep the two naming decisions for each filesystem. A second spelling must either preserve the first file as the sole entry or create an independent file with different bytes. Check case and canonical Unicode forms separately. Use safe prefixed slots for six device names. Require readback and cleanup beyond 260 characters, stable contents and modification time after renaming a hidden file, the Windows hidden attribute or POSIX dotfile permissions, hard-link identity, refused symlink writes and a consistent view through an open reader during replacement.

Require a competing process to encounter an exclusive lock, then a fresh process to acquire it after release. The CTest child fixture falsely reports success while the file is locked. The parent must fail that trial. Independently hold the first byte with Python on Windows or use a whole-file advisory lock on POSIX. Check the three exits for contention, release and a missing file in `children.json` against 3, 0 and 1. Preserve the original bytes and verify no extra file appeared. Compare the serial and parallel reports with the same executable digest. Keep missing capabilities visible on restricted filesystems and mobile platforms. These results cover the tested storage location only.

## S07 and S08 desktop recovery

Run the [recovery test](../../scripts/verify_tally_recovery.py) with `python3 scripts/verify_tally_recovery.py /absolute/path/to/orbit new-output` as an ordinary Linux user with Xvfb, xdotool, Mesa and Pillow. Use each build in turn. The test owns a fresh display, home directory and profile. It migrates a three-byte v1 fixture, checks that reopening leaves the migrated file intact and saves a second value. Denying directory writes must leave the saved bytes unchanged and display the unsaved value on screen.

After restarting, the driver limits just the test process to three bytes per file and requests another change. Require a real SIGXFSZ exit, the expected three-byte prefix of the interrupted backup, and unchanged committed files. Reopen, check the tally and clean staging slot, retry the change and reopen once more. Keep the eight screenshots, checksums and observed signal. The file-size limit does not exercise a filesystem quota, directory synchronization or power loss. A synthetic legacy record still needs comparison with a historical installation.

### Synchronizing a tally save

Check both publications in order. When a previous value exists, Orbit writes that backup first. For each file it flushes the C stream and asks the OS to synchronize the staged contents before closing and renaming. On Linux and Android the next step synchronizes the parent directory. The [Linux fsync manual](https://man7.org/linux/man-pages/man2/fsync.2.html) distinguishes the file from its directory entry. On Windows Orbit uses [the CRT commit operation](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/commit?view=msvc-170) and requests write-through replacement with [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw). Verify Windows behavior separately. An API request alone cannot demonstrate survival of a power cut.

On Linux, build the ordinary CMake project with tests enabled, then run `ctest --test-dir build -R orbit_storage_sync_test --output-on-failure`. Only this test executable wraps `fsync`. At each of the four synchronization points it injects an interrupted call, an I/O error and the death of a child writer. An interruption must retry the same operation. An I/O error must reach the caller. A fresh reader must recover the correct complete value and discard any staging file. If the last rename already succeeded, the new value is visible even if the directory sync failed. Retrying that value must synchronize the directory again without overwriting the backup.

Trace S07 on both production executables as a separate check. For each successfully published tally, require a completed file sync before the rename and a directory sync afterward. Keep the system-call trace, error cases and backup observations. Test physical storage and real power interruption separately.

### Exhausting a private filesystem

Run the [capacity test](../../scripts/verify_tally_capacity.py) against each local build on Linux. It requires the same desktop tools, util-linux and permission to create private user and mount namespaces. Run as an ordinary user. The test mounts a 512 KiB tmpfs with 48 inodes inside a private mount namespace. A second user namespace restores the caller’s numeric user and group IDs before Xvfb and the app start. The test checks the mount type, limits and effective capabilities before filling the volume. A host that disallows these namespaces still needs a capacity test on another machine.

```sh
python3 -B scripts/verify_tally_capacity.py /absolute/path/to/orbit new-capacity-results
python3 -B scripts/verify_tally_capacity.py /absolute/path/to/orbit new-capacity-results --verify
```

Force three real failures. First, leave no free pages for the backup. Next, leave exactly one page so a new backup succeeds and the main save cannot flush. Finally, exhaust inodes while data space remains. In each trial require the kernel to return `ENOSPC`, the window to show the unsaved value 2 and the last committed tally to remain 1. Release space and restart. Verify the app loads 1, saves 2 on retry and reopens at 2. Compare the screenshots with the reference glyphs and check the raw save and backup records, including checksums. Replay reads the evidence and hashes the executable without launching it.

A full tmpfs tests allocation failure. Per-user quota errors, persistent directory synchronization and power loss need separate evidence.

### Real quota and restart controls on Linux

Use a disposable guest with no network or host directory sharing. The local archive for source revision `c075e2ae58` includes the drivers and raw console output under `tests/build/C++/runs/c075e2ae58/guest/`. Use the source and packaged versions of the storage code separately. Check both against the archive manifest before compiling.

1. Mount a fresh 2 MiB tmpfs with 256 inodes. Run as an unprivileged user with a hard limit of eight inodes, then repeat with a 64 KiB block limit on a fresh mount. Save 0 and 1, use bounded writes to reach `EDQUOT` and confirm the volume still has free pages and inodes. Saving 2 must fail without changing either record. After releasing the filler, a new process must load 1, save 2 and restore 1. Also point each unmodified application at a one-inode temporary directory and require S07 to report the actual error. Recheck without the limit.
2. On a fresh disposable 32 MiB ext4 image, save 0 then 1 and synchronize the baseline. Stop only the guest process immediately before and after each of the four real sync calls while saving 2. Boot a new guest from that image. Check the raw record lengths, CRCs, journal recovery, pending-file cleanup, retry, restore and clean filesystem check. Keep one log per interruption.
3. Before the final rename, the current value must still be 1. Between the rename and directory sync either complete record may survive. After a successful directory sync, require 2. The same rule applies to the earlier backup change from 0 to 1. Record the observed outcome separately from the allowed outcomes. Killing the guest leaves the host and its storage powered. Physical power loss remains untested.

## B09 and B10 native library evidence

Run the [extension checks](../../scripts/orbit_extension.py) through the ordinary and packaged comparison driver. Use the same source tree for both. The C library and its callers compile in separate translation units. The C control calls C first, then C++ calls C and C calls C++. Require a 24-byte record with offsets 0, 8 and 16, an exact four-float return and all 20 mixed arguments in their original positions. The two sums alone cannot detect an argument permutation. Verify that swapping two integer arguments is detected.

Check the three bytes 41 00 FF, guard bytes, a capacity of two, producer-side release and callback order. The callback reenters the provider with context 7 on the caller thread and in a separate retained trial on a joined worker. Unregister it, release the context and require a subsequent dispatch to report no handler.

For each desktop build keep the Debug and Release probe logs. Move the app to a separate directory and leave the correct library only in the working directory. Require both checks to fail with the library name. Restore the library beside the executable and require both checks to pass. Retain all four reports and both file digests. The Android driver checks both APK slices and the running emulator's results separately.

The runtime trial catches a C++ exception inside the callback, returns 17 to C, observes both cleanup scopes once and retries successfully. Also check the generated template with two types, asynchronous ownership transfer and runtime type information. C++17 has no standard general reflection or managed collector. The checks cover the declared 64-bit C interface. Review other calling conventions, dependent library search paths, platform versions and real hardware separately.

On Linux, use the [library fault driver](../../scripts/verify_orbit_library_faults.py) with trusted local builds. It copies the executable to a temporary directory, compiles each altered C library separately and checks the affected case ID, error message and exit code. The app must detect all 14 changes. After the correct library is restored, B09 and B10 must both return zero.

```sh
python3 -B scripts/verify_orbit_library_faults.py tests/orbit orbit-results/direct/app orbit-results/faults-direct
python3 -B scripts/verify_orbit_library_faults.py tests/orbit orbit-results/packaged/app orbit-results/faults-packaged
```

## Android native library comparison

The [Android Gradle profile](../../scripts/orbit_android.gradle) applies the same [CMake settings](../../scripts/orbit_android.cmake) to both comparison builds. Clang maps the temporary checkout prefix to a relative path in debug information and file macros. The application keeps its assertions and its own ordinary Gradle project. [Run 50968196737](https://github.com/BatchRouter/ExeWiz/actions/runs/50968196737) exposed different absolute `stb_image.h` paths in both architectures. Identical pixel results could not establish identical native bytes.

Use `--android-libraries` to replay the comparison for runs with `native-libraries.json`. Read the library bytes from each APK. Require both the app and its extension for ARM64 and x86-64, reject duplicate entries, compare every native library and verify the recorded hashes. Keep APK signing and device execution as separate requirements. Android on ARM64 remains open until the native library is loaded and tested on a phone.

## Reproducing the desktop application files

Before CMake, Gradle or Xcode can run, the [source check](../../scripts/orbit_build_checks.py) reads the staged files, constructs their canonical manifest and predicts the complete EWZ digest in memory using Python’s ZIP writer. The ordinary build still runs before the ExeWiz packer. The driver uses the reviewed digest from `tests/orbit.sha256` for both builds. A package-only build uses the explicit trusted digest. Every build checks the private tree again after staging, including the independent Windows builds. A mismatch stops the build before configuration.

Each build saves `preflight.json` with the file count, package length, package digest and manifest digest. Use `--preflight` with the [host comparison](../../scripts/compare_orbit_hosts.py) to compare both records with the downloaded archive. A match establishes input identity at the time of this check. It cannot authenticate the reviewer or isolate a compiler from later filesystem changes.

After both ordinary and EWZ builds finish, run the [file comparison](../../scripts/orbit_repro.py). It first checks the project against the reviewed digest. It hashes each application file, including the native extension and assets. It writes both inventories and any differing names to `reproducibility.json`. A changed byte, extra file or missing payload must fail the comparison. Signing and managed installation produce separate artifacts.

```sh
python3 -B scripts/orbit_repro.py orbit-results
```

The previous Windows builds in [run 50938759904](https://github.com/BatchRouter/ExeWiz/actions/runs/50938759904) agreed on application behavior but differed in code and other sections. For MSVC the desktop driver now passes the same optional [CMake include](../../scripts/orbit_msvc.cmake) to both builds. To reproduce that step manually from the checkout, configure with `cmake -S tests/orbit/desktop -B tests/orbit/build -DCMAKE_PROJECT_OrbitLab_INCLUDE:FILEPATH=<absolute-path-to-orbit_msvc.cmake>` and build Release. Use a fresh project copy, keeping the sibling build folder under the project root.

The compiler receives `/d1trimfile` for the local root and `/Brepro`. The linker gets `/Brepro /INCREMENTAL:NO /MAP`. These settings depend on the MSVC toolset. Check for ignored flags and keep toolchain information and linker maps outside the delivered application. [Windows reproducibility notes](https://blog.assarbad.net/20230201/aiding-reproducibility-in-builds-with-ms-visual-c/) and [C++ deterministic builds](https://blog.conan.io/2019/09/02/Deterministic-builds-with-C-C%2B%2B.html) describe the path and timestamp issues. Compare the original bytes without rewriting or masking fields. A match on one host does not guarantee identical output on another compiler version.

In [run 50942698742](https://github.com/BatchRouter/ExeWiz/actions/runs/50942698742), those flags made the x64 extension identical. The executable still differed. The linker maps show different [MSVC unnamed namespace identifiers](https://stackoverflow.com/questions/54295742/how-to-get-reproducible-builds-while-using-unnamed-namespaces-with-msvc/75626281) in `main.obj` and different function addresses in `probe.obj`. The Windows comparison now controls the absolute source and build paths. It removes the private baseline tree, creates a fresh tree from the extracted archive at the same path and checks every copied source before running CMake. The output directories remain separate. This tests repeatability at a fixed path. Rebuilding at arbitrary paths remains a separate check, as does relocating the finished application.

### Repeating the Windows build on another runner

In [run 50970703374](https://github.com/BatchRouter/ExeWiz/actions/runs/50970703374) each Windows job produced identical ordinary and EWZ files. Comparing them with [run 50968196737](https://github.com/BatchRouter/ExeWiz/actions/runs/50968196737) revealed different executables even though the same compiler and SDK versions were recorded. The old temporary directory changed between jobs.

The [independent build driver](../../scripts/orbit_windows_rebuild.py) checks x64 and ARM64 separately. The ordinary and EWZ builds now use `orbit-results/stage/normal source` on Windows. The output directory must be new. Remove the entire staged project between builds, including the compiler outputs and fetched dependencies. A separate job on a fresh runner builds the ordinary source at the same path and again at `orbit-results/stage/other project`. Both names have the same length. Each independent executable must return 42 from the tally command. The first job runs the full application tests.

Download all artifacts from a single run to a fresh folder. Replay from the checkout that supplied the sources.

```sh
python3 -B scripts/orbit_windows_rebuild.py artifacts --verify windows-repeat.json
```

Check the job identities, source manifests, source EWZ digest, hashes of the resolved build roots, target architectures, MSVC settings and link maps. Require every file in both original builds to match the independent fixed-path build. The separate moved build reports exactly which files changed and how many generated identifiers changed. An exact match at the controlled path says nothing about a build under another path. A change in that control leaves path-independent reproducibility open.

## R02–R04 managed desktop installations

Run the [installer rehearsal](../../scripts/orbit_install.py) on Linux or Windows after the ordinary and EWZ builds finish. Use output that you just built and trust. The commands execute both native programs under your account. The driver creates separate temporary profiles for each trial, keeps private signing keys out of the evidence directory and never registers a file handler. On Windows, pass the path to `ewiz.exe`.

```sh
python3 -B scripts/orbit_install.py orbit-results --ewiz target/debug/ewiz
```

The reviewed source EWZ stays unchanged. For each build, the driver makes two signed native packages with the same executable, extension and assets. It changes the version and adds a matching text marker so that a stale extraction is visible. A third package has a different signing key. These local fixtures have a temporary update address and no public publisher identity.

- Install 1.0.0, execute the tally command and load the native extension through the managed app ID. Damage a staged data file, launch again and verify both a clean runtime and a preserved copy of the damaged file.
- Reject a half archive, an altered byte and a different publisher. On Linux, terminate the installer and updater at 64 KiB with SIGXFSZ. Check the exact partial bytes and the library state. Repeat the update with the signal ignored so the write returns an error. Verify that the prior package, approval, update choice and saved tally survive.
- Apply 1.1.0. Run P08 through the installed ID with one worker and again with automatic scheduling. Verify 32 batches in each run and require the launcher to preserve exit code 3 while external race and leak checks remain open. Reject an automatic downgrade, then remove and reinstall 1.0.0 for deliberate recovery. Check each release after launch. Remove it again and verify the receipts, runtime folders, preserved file, original packages and pre-existing tally.
- Review `direct-install/` and `packaged-install/`. Each contains command arguments, exit codes, diagnostics, timings, file digests and five B09 reports. These checks cover app-level management with local files. Public signatures, HTTPS interruption, clean OS accounts, menu integration, physical input and actual upgrades from a previous public binary require separate evidence.

### Linux application menu

Run the [menu test](../../scripts/verify_orbit_menu.py) on your own recent x64 or arm64 builds. Build the desktop launcher with its default features. Install the same Xvfb, software OpenGL, xdotool and Pillow dependencies as the other Linux interaction tests. The test also uses GIO, a private D-Bus session and Linux process handles.

```sh
cargo build --locked --bin ExeWiz --bin ewiz
python3 -B scripts/verify_orbit_menu.py orbit-results --ewiz target/debug/ewiz --launcher target/debug/ExeWiz
```

The driver puts the desktop launcher in a disposable profile. It activates the generated shortcut with `gio launch` for the first run, an automatic local upgrade and a deliberate reinstall of the previous version. Each window must belong to the staged executable. Compare its files with the original build and the expected version marker. Click Add once in each process, then verify both the saved bytes and the pixels shown after reopening. Removal must delete the shortcut and retain the save. Inspect the screenshots, shortcut text, logs and process IDs in `direct-menu/` and `packaged-menu/`. File association, actual menu discovery and OS account setup are separate checks.

## S10 database and archive evidence

Use an isolated temporary database. The portable check stores a raw archive, changes both the schema and the payload in one transaction, proves the old row is still readable through another connection, checks contention, rolls back and commits a second migration. Compare each 17-byte read with the source, including the final short read. Reject a one-byte read beyond the end. Require a clean integrity check on reopen. The archive test also rejects truncated prefixes, corrupt headers, invalid runs and incorrect CRCs.

On desktop, run the separate native test writer under the [interruption driver](../../scripts/orbit_database.py). Wait until it flushes an uncommitted replacement, check for a busy writer from a second process and terminate only the disposable writer. Preserve the interrupted database and rollback journal before reopening. Recover the exact committed row, issue a new transaction and check it after another reopen. Replay recovery from copies and compare the recovered bytes. Keep this evidence separate from the in-app result. Android still requires its own process-death evidence. These checks cover SQLite and the declared Orbit archive format. They do not establish device power-loss behavior.

See the SQLite documentation on [transaction modes](https://sqlite.org/lang_transaction.html), [incremental BLOB reads](https://sqlite.org/c3ref/blob_read.html) and [rollback journal recovery](https://sqlite.org/lockingv3.html).

## Work in this order

1. **Freeze the test contract.** Generate the [case checklist](Orbit%20case%20checklist.md) from the catalog. For each case define the fixture, independent expected result, tolerance, time limit, negative control, actual owner and evidence to retain. Add the research subtests below. Independently review golden data. Never take the first C++ output as the expected answer.
2. **Prove the build path.** Package the unmodified export twice. Check archive members and digests before invoking compilers. Relocate to a path with spaces and Unicode. Test a new unrelated C++ project, a changed limit of 7, a renamed module, a missing dependency and a broken shader. Check offline compilation after verified provisioning. Invalidate caches on any relevant input change. Reject altered archives and interrupted products.
3. **Prove deterministic behavior.** Exercise debug and optimized C++ on Clang, GCC and MSVC where available. Compare defined arithmetic, text, state transitions and serialized bytes with independently generated fixtures. Use sanitizers where supported. Minimize a mismatch into a new test. Treat undefined behavior in the fixture as a fixture defect.
4. **Prove rendering and media.** Exercise the actual shader, loaded texture and submitted audio samples. Capture the cube, intermediate shape, sphere and return at fixed simulation times 0, 1.5, 3, 4.5 and 6 seconds. Compare silhouette, normals, lighting, depth, edge continuity and moving-image position against an independent reference. Check a frozen frame, a blank frame, wrong color channels and incorrect geometry. Pixel changes alone are insufficient.
5. **Prove system behavior.** Drive file saves, network traffic, IPC, worker shutdown, denied permissions and fault recovery from the app. A local fixture server independently records what arrived. Verify files, socket closure, thread counts and cleanup outside the app. Retry under cancellation, suspend and pressure.
6. **Prove the user experience.** Drive actual controls and accessibility APIs. Verify resize, text input, touch, focus, sleep, background, restoration and reopening. Capture error screens as well as success. Confirm no secrets or unrelated user content enter reports.
7. **Prove the release.** Install on clean standard-user accounts and physical phones. Verify signatures and system prompts without disabling protections. Exercise upgrades from the previous release, cancellation, rollback, uninstall and reinstall. Compare repeatable cold and warm performance against the normal build on the same host. Publish measured scope and limitations.
8. **Freeze the reference for other languages.** Version the input vectors, expected results, UI actions, protocol, schema and tolerances. An independent implementation must pass the same contract with its own standard tools before packaging. A shared launcher result never counts as proof that the language rendered, sent a packet or handled an error.

## Research that determines the tests

| Cases | What the reference must prove | Supporting study |
| --- | --- | --- |
| B01–B11 | Source provenance, native instructions, calling convention, runtime boundaries, dependencies, caching and actionable build failures. Exercise exceptions, templates, ownership across callbacks and the native UI bridge. | [ABI and linking](../research_notes/Compiler%20qualification%20and%20language%20support/test-abi.md), [offline builds](../research_notes/Compiler%20qualification%20and%20language%20support/test-builds.md) |
| L01–L09 | Compare independent byte vectors and seeded variants. Check all 480 signed samples, boundary values, byte order, signed zero, NaN classification, Unicode and locale. Test only defined C++ operations. | [Language semantics](../research_notes/Compiler%20qualification%20and%20language%20support/test-semantics.md) |
| S01–S10, P01–P09 | Verify path isolation, interrupted writes, migration, concurrent clients, bounded workers, cancellation, terminal restoration, leaks and recovery. Keep SDK-specific fixtures external to the application. | [Storage and process services](../research_notes/Compiler%20qualification%20and%20language%20support/test-services.md) |
| N01–N12 | Use local IPv4 and IPv6 endpoints, TCP, UDP, DNS, HTTP, TLS and streaming fixtures. Verify the C++ socket operation independently. Include partial reads, delay, refusal, cancellation, untrusted certificates and offline recovery. | [Network tests](../research_notes/Compiler%20qualification%20and%20language%20support/test-services.md) |
| G01–G10, A01–A05 | Test the shader and rendered output, all 256 RGBA vectors, codecs, sample buffers, loopback audio, video sync and sensor permission changes. Separate generated media from real playback. | [Graphics and media](../research_notes/Compiler%20qualification%20and%20language%20support/test-graphics.md) |
| U01–U07, R01–R10 | Verify native interactions, accessible controls, OS integrations, agent permissions, package trust, resource limits and clean installation. | [Installer study](Installer%20compatibility.md), [mobile constraints](Native%20mobile%20builds.md) |

Use all applicable P0 subtests in those studies. Include P1 coverage for features the product promises. Preserve a documented scope decision for a language-specific feature such as garbage collection that standard C++ does not provide.

## Evidence and handoff

The [comparison driver](../../scripts/orbit.py) builds the app directly, then packages and rebuilds it. Use [the build instructions](Native%20mobile%20builds.md#reproduce-the-comparison) and the [Mac handoff](Native%20mobile%20builds.md#run-the-apple-checks-later). Put the app, source copy and results under `tests/build/C++/`. Preserve one directory per candidate and attempt, including failures.

Record the OS version, CPU, binary identity, selected slice, toolchain, dependencies, driver, hardware or virtual status, power profile, build flags, case ID and owner. Keep direct and packaged artifacts separate. Store raw frame intervals in time order, reference images, input traces and measurements. Recompute percentiles and slow-frame counts outside the app. Measure verification, compile, cached launch, first usable frame, input latency, peak memory, disk, handles and sustained behavior separately. Alternate the order of comparable trials and retain outliers with reasons. A six-second software run cannot support a fastest claim.

To compare a hosted run, use a checkout with the same project sources and package digest. Obtain the five non-Apple artifacts and use [the host comparison script](../../scripts/compare_orbit_hosts.py) with two new output directories. It reads binaries and reports without launching downloaded programs.

```sh
gh run download "$RUN_ID" --dir "tests/build/C++/downloads/$RUN_ID"
python3 -B scripts/compare_orbit_hosts.py --interactions --installs --reproducible --tls --scaling --children --terminal --images "tests/build/C++/downloads/$RUN_ID" "tests/build/C++/comparisons/$RUN_ID"
```

Use `--children` to require P01 and P02 and replay each desktop counter transcript. Omit it for earlier runs. Use `--terminal` to replay P05 against the runner identity recorded during installation. Older runs without these transcripts require omitting this flag.

Use `--scaling` to replay the 36 reports per desktop host and verify the saved summaries. Omit it for earlier runs.

Use `--tls` to require N07 in every catalog and all eight independent peer outcomes on each desktop and emulator build. Earlier Android runs only exercised the in-app server. The Windows workflow creates a separate Python environment using hash-pinned wheels from [cryptography](https://pypi.org/project/cryptography/51.0.1/), [cffi](https://pypi.org/project/cffi/2.1.1/) and [pycparser](https://pypi.org/project/pycparser/3.12/). Retain the native test client separately from the six delivered application files. The verifier checks the client and app digests, machine type, identities, error codes, exit status and request counts. The earlier [Windows run](https://github.com/BatchRouter/ExeWiz/actions/runs/50947717143) passed the in-app case but lacked the Python server dependency. Omit `--tls` when replaying those older results.

Use `--reproducible` for desktop builds with complete file inventories. Omit it for earlier runs. Use `--installs` to replay the four desktop hosts’ installation logs and case exports without executing any binaries. Omit it for older runs that lack these records. Use `--interactions` for current candidates with Python Pillow installed. The audit decodes the captured images and checks the Linux focus rings and tally pixels. Omit it to inspect older runs that lack input traces. Their input column will read “Not audited”. Keep these checks separate from physical input and accessibility review.

- On Linux, the [window test](../../scripts/orbit_interaction.py) uses a private X display and profile. It checks the visible tally and keyboard focus, reopens the app, tests a second window and preserves a damaged save. Cancel a run, start another and export twice. During the six-second trial, `running` must be true and G04 must still be pending. At completion, `running` must be false. A previous build incorrectly reported completion as soon as the background work ended.
  For functional checks the driver now waits for the button to show hover, holds a single press through two new rendered frames and waits for hover to clear after release. It never submits a second click automatically. Keep short-pulse input loss and actual input-to-present latency in U07. A successful held click cannot stand in for those measurements.
  The independent [press test](../../scripts/verify_orbit_presses.py) pauses only the test process in its private X server. It submits four sequences of complete clicks, including multiple positions, and moves the pointer away before resuming the process. Check the visible number against the keyboard control and compare both the current and previous record with independently encoded values. This detects a dropped press or a wrong ordering even when the final count alone would look right. Keep the hardware latency check open.
- On hosted Windows, the [input test](../../scripts/orbit_windows_interaction.py) sends messages to the window owned by the test process. Compare the saved tally bytes after each action and after reopening the application.
- On Android, the comparison driver installs a separate test APK on an empty emulator. Check the input trace and screenshots, the two distinct process IDs and the restored tally of two. Keep the emulator results separate from ARM64 phone runs.

Desktop builds request uncapped rendering. To reproduce the frame measurement, run `orbit --check --report smoke.json` with a fresh output path. Divide the number of frame intervals by elapsed seconds and check the recorded median and 95th percentile. Retain the renderer, window size and other GPU load. These measurements describe the application loop. Measuring scanout requires separate display evidence.

Open `hosts.md` for the table or `hosts.json` for the per-build machine data, artifact hashes and case statuses. The comparison rejects missing or reordered cases, incorrect executable types and results that differ by case even if their totals match. For desktop replay use `orbit --watch` to leave the result visible or `orbit --suite full --report catalog.json --evidence graphics` for unattended collection. In a separate copy, change `normalize(normal)` to `-normalize(normal)` in `assets/orbit.fs`. Check that G02 and G07 fail, then rerun the original copy. Preserve the two screenshots, both shaders and the binary hashes.

Run the evidence audit after each candidate. The [audit script](../../scripts/qualify_orbit.py) validates coverage, target identity, comparison records and file digests. It cannot determine whether a screenshot looks right, a report is truthful or a permission was granted. Review those artifacts before signing off.

```sh
python3 scripts/qualify_orbit.py --checklist
python3 scripts/qualify_orbit.py tests/build/C++/qualification
```

A missing evidence directory produces an incomplete audit. Put only reviewed, redacted evidence in the repository. In each handoff, report the exact revision and digest, passes by target, open case IDs, missing prerequisites, failures, next executable test and links to the artifacts.

### Recording a decision

Create a template with `python3 scripts/qualify_orbit.py --template linux-x64 --version current`. Save its output as `<audit-root>/linux-x64/current/run.json` in a new candidate directory. Use the same layout for other targets. The template supplies the exact catalog and package digests. Fill in the source and runner Git IDs, frozen fixture and policy digests, OS version, hardware, driver, native binary identity, compiler and reviewer. Keep virtual runs in a separate directory.

For each case, record the owner, expected and observed behavior, status and three SHA-256 values for the evidence files in its directory. For example, `G02/direct.json`, `G02/packaged.json` and `G02/comparison.json` sit next to `run.json` under the environment directory. Each file must contain the matching `case`, `mode` (its filename stem), `status` and an `observation` describing the measurements and artifacts. Include relevant raw outputs and their digests in that record. For packaging-only operations the direct record describes the control condition. Do not invent a direct operation that the platform cannot perform. The audit checks the three records. The reviewer must inspect referenced raw artifacts independently.

The trial button and audit have separate exit conventions. The current smoke mode uses `--check`. The intended suite uses exit 3 for incomplete coverage, 4 for cancellation and 5 for timeout. The evidence audit uses 0 for complete records awaiting review, 1 for incomplete records and 2 for invalid usage or a stale checklist.
