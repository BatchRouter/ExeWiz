# Native platform test evidence

## Where the desktop tests run

The [native workflow](../../.github/workflows/native-source.yml) uses separate Linux, macOS and Windows runners on x64 and ARM64. Each one compiles the source packages locally. Checks compare the launcher and output machine types, run the programs and record the results. Keep the host, graphics driver, compiler and application version with any performance result.

A Linux Docker container is useful for repeating Linux builds. It [shares the host kernel](https://docs.docker.com/build/building/multi-platform/). Changing the target architecture does not provide a Windows or macOS desktop. Microsoft [distinguishes Windows containers from interactive desktop sessions](https://learn.microsoft.com/en-us/virtualization/windowscontainers/quick-start/lift-shift-to-containers). To test locally on a Mac, Apple documents [macOS guests on Apple silicon](https://developer.apple.com/documentation/virtualization/running-macos-in-a-virtual-machine-on-apple-silicon). The hosted runs below use the requested operating systems directly. No local Windows or macOS Docker guest was used.

Use the hosted results to check compilation and window behavior on those runners. Repeat on physical hardware before claiming GPU performance, audio output, display scaling, suspend or device permissions.

## Five compiler profiles on six hosts

[Run 50885744972](https://github.com/BatchRouter/ExeWiz/actions/runs/50885744972) at `7cd31c7` added an independent C# Native AOT program to the four-language comparison. The [program results](7cd31c7-sum.json) contain 30 comparisons with direct builds. See the [C# table](../native/sum/README.md#five-programs-on-six-hosts) for executable sizes and the limits of this result.

We checked all [18 artifact digests](7cd31c7-artifacts.json) before collecting the [92 platform reports](7cd31c7.json). The eight sample digests and every per-case outcome matched `bcbe5ab` in both modes. A desktop run still covers 28 of 83 cases for each native profile. The extra compiler comparison does not change that total.

To repeat the [combined workflow check](#check-a-combined-workflow-run), use commit `7cd31c76be71b29534d4ec517a09df3c7247fe17` and run `50885744972`. Add `--include-csharp` to the source collector. Compare the three files with the corresponding `7cd31c7` results.

## Network checks on six hosts

[Run 50866869827](https://github.com/BatchRouter/ExeWiz/actions/runs/50866869827) at `6c75a21` passed on Linux, macOS and Windows, each on x64 and Arm64. The [92 reports](6c75a21.json) cover 46 of 48 language and host combinations in each mode. All 46 made a TCP connection from the sample itself, read the expected HTTP response and rejected a truncated one (N12). The two missing Java Native Image builds are Windows Arm64 and macOS x64.

| Host | Native | Runtime | Headless passes | Desktop passes | FPS range | p95 frame interval range (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Linux Arm64 | 6 | 2 | 190 | 222 | 37.14–38.22 | 27.68–30.46 |
| Linux x64 | 6 | 2 | 190 | 222 | 42.86–44.80 | 23.83–26.95 |
| macOS Arm64 | 6 | 2 | 190 | 222 | 6.76–9.06 | 134.61–518.34 |
| macOS x64 | 5 | 2 | 166 | 194 | 3.39–10.62 | 119.69–396.09 |
| Windows Arm64 | 5 | 2 | 166 | 194 | 40.77–47.96 | 22.49–30.05 |
| Windows x64 | 6 | 2 | 190 | 222 | 51.61–53.52 | 19.71–22.87 |

The 1,092 headless and 1,276 desktop passes include repeated checks. A single native desktop run passed 28 of 83 cases. The other 55 comprise 41 planned checks, nine device checks and five permission checks. Each of the 12 Python and Node.js combinations passed 27 desktop cases. They use local interpreters and cannot supply a native executable for B02. Every report keeps `qualified` false.

Frame ranges span the individual runs on each host. The shared renderer used llvmpipe on Windows and Linux and Apple Software Renderer on macOS. The slowest p95 exceeded half a second. A moving image can pass the motion check and still stutter. These readings cannot rank language speed or physical GPUs.

The [24 independent builds](6c75a21-sum.json) compared the same Sum sources built directly and through EWZ. The programs passed the behavioral checks in all pairs. Fourteen pairs produced identical executable bytes. Ten differed. The [18 archive digests](6c75a21-artifacts.json) identify the downloaded workflow inputs.

### Repeat with the installed lab revision

[Run 50868514862](https://github.com/BatchRouter/ExeWiz/actions/runs/50868514862) at `bcbe5ab` repeated both modes on all six hosts after the change to Unix staging permissions. All eight package digests, execution types and per-case outcomes matched across the [92 reports](bcbe5ab.json). The [24 independent comparisons](bcbe5ab-sum.json) used the same sources and checks. Thirteen executable pairs matched byte for byte. The only change in that classification was C on Windows x64. Both builds still passed their tests, but their output hashes differed in the repeat. The evidence does not establish a cause. The [archive record](bcbe5ab-artifacts.json) contains the 18 verified workflow digests. The table above retains the first run's timings.

## Language network checks on Linux x64

The [16 local reports at e415a53](e415a53-linux.json) cover eight programs in both headless and windowed mode. Each program sent an HTTP/1.0 request over its own TCP connection and returned an eight-byte response. In a separate process it rejected a seven-byte body advertised as eight, wrote no output and returned status 2. All connections used IPv4 loopback. The server sent the body in two writes. The OS may deliver both writes together.

Across 83 catalog entries, each of six native builds passed 24 headless checks and 28 windowed checks. Python and JavaScript used installed runtimes and passed 23 and 27 respectively. That gives 190 headless and 222 windowed passes, including repeated tests. No automated check failed. The remaining 55 entries for each native desktop run still need evidence. The new N12 result covers one specific HTTP exchange. It gives no evidence about DNS, TLS, proxies or connection recovery.

The window runs used Xvfb and llvmpipe (LLVM 20.1.2) while other builds and extraction checks were running. The shared renderer recorded 6.90–14.64 FPS and p95 frame intervals of 93.0–227.5 ms. Use these readings to reproduce the test under load. They cannot establish GPU performance or rank the language implementations.

Follow the [SDK instructions](../../sdk/conformance/README.md#run-the-full-platform-checklist) with the matching checkout and a working desktop. Use new output directories. The [collector](../../scripts/collect_local_suite.py) checks identities, the networking result and frame measurements, then retains the original report hashes and case timings.

```sh
python3 scripts/check_suite.py target/debug/ewiz headless
python3 scripts/check_suite.py target/debug/ewiz desktop --window
# Run the collector from the current checkout against those report directories.
git show e415a53:sdk/conformance/SUITE-SHA256SUMS > tested-hashes.txt
python3 scripts/collect_local_suite.py headless desktop --checksums tested-hashes.txt > linux.json
```

The [first Windows jobs](https://github.com/BatchRouter/ExeWiz/actions/runs/50865394725) failed during C++ compilation on both CPUs. The socket header defined macros that conflicted with `std::min` and `std::max`. The [fix](https://github.com/BatchRouter/ExeWiz/commit/dc5a97b) defines `NOMINMAX` before including that header. Only the C++ archive hashes changed. The Linux results above retain their original package hashes.

## HashWiz file checksum trial

The [HashWiz change](https://github.com/BatchRouter/HashWiz/commit/f1d2ede0bacb059addd277c17c2ef210b232164a) uses ring 0.17.14 for streaming SHA-256. On a Linux x64 Core i7-7600U, median CPU time for the CLI fell from 627.65 to 368.82 ms on a generated 64 MiB file. GNU sha256sum 9.4 took 331.39 ms. Other builds ran during the trial. A general speed claim would require more workloads, hosts and controlled runs.

The [driver](hashwiz-compare_linux.py) and [36 samples](hashwiz-linux-i7-7600u.json) are unchanged copies from that Apache-2.0 HashWiz revision. Build the previous CLI at `4253da3` and the trial with Rust 1.100.1 using `cargo build --locked --release --no-default-features --bin hwz`. Run `python3 research/results/hashwiz-compare_linux.py /path/to/previous/hwz /path/to/trial/hwz` with Python 3.11 or later and GNU sha256sum. The driver validates every result against hashlib, rotates the order and retains the executable and input digests. These are CLI measurements. They exclude EWZ launch and installation time.

## Six-host comparisons before the language network check

[Run 50861716140](https://github.com/BatchRouter/ExeWiz/actions/runs/50861716140) at `d37e6bc` reproduced the previous [92 reports](d37e6bc.json) on package identity, execution type and every case outcome. The [24 independent programs](d37e6bc-sum.json) passed their behavioral checks. Fourteen builds matched the direct compiler byte for byte. The other ten differences extended beyond a COFF timestamp or used a different binary format. The [18 archive hashes](d37e6bc-artifacts.json) identify the source data. These packages predate N12 in the language samples.

[Run 50858603426](https://github.com/BatchRouter/ExeWiz/actions/runs/50858603426) at `08bb20b` matched all [92 platform reports](08bb20b.json) from the previous run on package identity, execution type and individual case outcomes. The [24 independent builds](08bb20b-sum.json) all passed their behavioral checks. The Windows x64 C program changed from equal to unequal executable digests. See the [compiler comparison](../native/sum/README.md#repeat-builds-on-windows) and [18 archive digests](08bb20b-artifacts.json). To repeat the collection below, substitute `08bb20bd68057354452dba884d2d00f63ba5f580` and `50858603426` and compare against the three files beginning with `08bb20b`.

[Run 50850197618](https://github.com/BatchRouter/ExeWiz/actions/runs/50850197618) at `8d2514a` reproduced every platform case outcome at `8a0c58f`. The [92 reports](8d2514a.json) include 1,046 headless and 1,230 window passes across 46 language and host combinations. The [independent compiler comparison](../native/sum/README.md#four-programs-on-six-native-hosts) separately checks four command-line programs. These observations do not increase the number of implemented cases in the 83-case catalog.

The [combined workflow at d47205a](https://github.com/BatchRouter/ExeWiz/actions/runs/50834013820) ran both modes on six native OS and CPU combinations. The [92 archived reports](d47205a.json) contain 1,046 headless and 1,230 window checks that passed, including repeated checks. Each of the 34 compiled profiles passed 23 and 27 checks respectively. The 12 runtime profiles passed 22 and 26. The [83-case catalog](../reports/EWZ%20platform%20qualification.md) includes tests that still need implementation, permission or hardware.

| Host | Compiled | Runtime | Headless passes | Window passes | Renderer |
| --- | ---: | ---: | ---: | ---: | --- |
| linux-arm64 | 6 | 2 | 182 | 214 | llvmpipe (LLVM 20.1.2, 128 bits) |
| linux-x64 | 6 | 2 | 182 | 214 | llvmpipe (LLVM 20.1.2, 256 bits) |
| macos-arm64 | 6 | 2 | 182 | 214 | Apple Software Renderer |
| macos-x64 | 5 | 2 | 159 | 187 | Apple Software Renderer |
| windows-arm64 | 5 | 2 | 159 | 187 | llvmpipe (LLVM 23.1.7, 128 bits) |
| windows-x64 | 6 | 2 | 182 | 214 | llvmpipe (LLVM 23.1.7, 256 bits) |

All six jobs also tested the [independent Go applications](#independent-go-applications), including the loop-variable result, rejection of newer syntax and the same-size edit. The packaged applications used the same eight source digests as the earlier runs. The shared renderer used software on every host. No physical GPU or speaker was measured.

## Recheck of the installed test kit

The [six-host rerun at 8a0c58f](https://github.com/BatchRouter/ExeWiz/actions/runs/50842096291) reproduced all eight source digests and every per-case outcome from 0d80da0. The [92 reports](8a0c58f.json) include the original report hashes and frame intervals. The two unavailable Java targets remain open. The strongest result for one profile was 27 of 83 checks in a desktop window. A green run means the implemented checks passed.

I also tested the [Linux x64 build from the same commit](https://github.com/BatchRouter/ExeWiz/actions/runs/50842096401) in an isolated X11 session. Rust passed 27 checks. JavaScript passed 26 using its runtime. The foreground runner matched GrepWiz on a Unicode file path, literal shell metacharacters, piped bytes, output streams, exit codes 0, 1 and 2, and Ctrl+C. This build is a development kit. The public 0.5.1 runner lacks that foreground command.

## Repeat after correcting the frame sampler

[Run 50839913355 at 0d80da0](https://github.com/BatchRouter/ExeWiz/actions/runs/50839913355) passed the same 46 profiles in both modes. The [92 reports](0d80da0.json) retain 1,046 headless and 1,230 window passes. The JavaScript profile on macOS ARM64 recorded 53 frame intervals and four screenshots in 6.24 seconds on Apple Software Renderer. The [collector](../../scripts/collect_suite_reports.py) independently checked all 46 sets of frame timings and motion samples against their reported outcomes. The run did not reproduce the earlier multi-second stall. A controlled delay tested that condition separately.

## A slow macOS run exposed a timing error

In a [repeat on macOS ARM64](https://github.com/BatchRouter/CoreWiz/actions/runs/50836904655/job/156898500941) at ExeWiz 814c629, the JavaScript window recorded [three frame intervals](814c629-macos-arm64-js-failure.json) of 279, 2,537 and 4,874 ms. Apple Software Renderer returned one screenshot in 7.69 seconds. The lab closed the measurement after its 6.2-second minimum. A single screenshot could not establish motion, so the cube, moving image and frame delivery checks failed. The evidence does not establish why the renderer was slow.

The lab now requests one screenshot at a time and waits for four samples and at least four frame intervals. It still measures at least one full six-second cycle. At 30 seconds it stops requesting samples and reports missing evidence as a failure on the next update once the worker finishes. Slow intervals count toward the reported frame times. A pass establishes movement and frame delivery. It sets no minimum acceptable frame rate.

For a [controlled delay on Linux x64](linux-x64-js-delayed.json), I started the JavaScript suite in an Xvfb window, waited 1.45 seconds after the window appeared, suspended the lab process for 7.5 seconds with SIGSTOP and resumed it with SIGCONT. The report retained the 7,637 ms interval and all four screenshots. It measured 2.01 FPS over 9.93 seconds and passed 26 checks. This tests recovery from a stall. It does not measure typical performance.

## Earlier three-window run

At [ExeWiz 814c629](https://github.com/BatchRouter/ExeWiz/tree/814c6296fbf51fe782d01024de81c6e60802dfa7), the suite passed every check it executed. It implemented at most 27 of the [83 catalog entries](../reports/EWZ%20platform%20qualification.md) per run. A passing run establishes only the checks reported for that app, machine and mode.

| Runs | Profiles | Checks passed | What ran |
| --- | ---: | ---: | --- |
| [Headless](https://github.com/BatchRouter/ExeWiz/actions/runs/50830604944) | 46 | 1,046 | Linux, Windows and macOS on x64 and ARM64 |
| [Desktop](https://github.com/BatchRouter/CoreWiz/actions/runs/50830745753) | 24 | 642 | Linux x64 and Windows x64 on Mesa llvmpipe, macOS ARM64 on Apple Software Renderer |
| Local desktop | 8 | 214 | Linux x64 on a private X11 display with Mesa llvmpipe |

The [archived results](814c629.json) contain the package digests, original report hashes, outcomes by catalog ID, timings and frame samples. Counts include repeated checks. The eight programs share a Rust host for the window, shader and network probes. Frame timings include presentation and scheduling. They cannot establish GPU performance or compare language speeds.

C, C++, C#, Go and Rust ran natively on six hosts. Java used GraalVM Native Image on four. Windows ARM64 and Intel macOS lacked that JDK build. Python and JavaScript required runtimes. Native desktop reports each show 27 passes, 42 planned checks, nine device checks and five checks that require permission. Runtime profiles lack the native-output pass. Headless runs leave four window checks untested. All reports keep `qualified` false.

## Reproduce the checks

Use the [suite setup and toolchains](../../sdk/conformance/README.md) and a fresh output directory for each command. On Windows use the path to ewiz.exe. The [ExeWiz workflow](../../.github/workflows/native-source.yml) now requests both modes on all six hosts. It omits Java on two hosts. Its ephemeral Windows jobs verify a pinned [Mesa llvmpipe archive](https://github.com/mmozeiko/build-mesa/releases/tag/26.3.2) for the corresponding CPU. The archive above predates this workflow change. The [desktop workflow](https://github.com/BatchRouter/CoreWiz/blob/f1c61e3231b73dd9d369d2a83409223d93c063cf/.github/workflows/ewz-desktop.yml) pins the tested ExeWiz revision and graphics setup.

```sh
python3 scripts/check_suite.py target/debug/ewiz headless-reports
python3 scripts/check_suite.py target/debug/ewiz desktop-reports --window
```

The [test driver](../../scripts/check_suite.py) checks each generated package against the [eight source digests](../../sdk/conformance/SUITE-SHA256SUMS) and checks each outcome. To reconstruct the archive from original artifacts, put each set of language JSON files under `evidence/headless/HOST` or `evidence/desktop/HOST`. Use host names such as `linux-x64` and `macos-arm64` from the JSON. Put the additional local reports in `evidence/local`, or omit the last option for hosted evidence alone. Run the [collector](../../scripts/collect_suite_reports.py) against the matching catalog and digests.

```sh
python3 scripts/collect_suite_reports.py evidence \
  --commit 814c6296fbf51fe782d01024de81c6e60802dfa7 \
  --headless-run 50830604944 --desktop-run 50830745753 \
  --local-linux evidence/local > collected.json
```

For a combined ExeWiz workflow run, omit `--desktop-run` and supply six host directories for each mode. The collector checks host, language, package and case order. It recalculates FPS, median, p95 and the number of frames over 33.333 ms from the raw intervals. It rejects a motion pass without four nonblank samples that change between successive captures. The [regression cases](../../scripts/test_graphics.py) include a genuine failed report, a deliberate pause, altered timings and frozen images. Both earlier archives passed these checks across 78 window reports. The workflow run IDs and revision come from the person collecting the evidence. Check them against the workflow and checkout logs before publication. The combined archive omits raw diagnostics and screen captures. The two individual timing reports linked above retain their case details. New runs produce new timings and hashes.

## Check a combined workflow run

The [downloader](../../scripts/fetch_native_reports.py) checks the source workflow, commit and successful conclusion before downloading anything beyond metadata. It checks the SHA-256 of every archive and accepts only the expected JSON files for each runner. The [18 archive digests](6c75a21-artifacts.json) came from the GitHub Actions artifact records. The [source collector](../../scripts/collect_source_reports.py) compares host identities and reviewed package pins, validates the case counts and retains the original JSON digests. A differing executable hash remains visible.

Use Python 3.11 or later and an authenticated GitHub CLI. Run the collectors with the package checksums and catalog from the tested revision. The commands below use the network test at `6c75a21`. This checkout includes the matching catalog, checksums and archived results. Run from the repository root with a new output directory. Original workflow artifacts expire after seven days. The three JSON files checked into this directory retain the public results after expiration.

```sh
sha=6c75a21b0cd2e70051c9dfe6f216a4e21d49756b
run=50866869827
python3 scripts/fetch_native_reports.py evidence --commit "$sha" --run "$run"
python3 scripts/collect_source_reports.py evidence --commit "$sha" --run "$run" > sum.json
python3 scripts/collect_suite_reports.py evidence --commit "$sha" --headless-run "$run" > suite.json
cmp sum.json research/results/6c75a21-sum.json
cmp suite.json research/results/6c75a21.json
cmp evidence/artifacts.json research/results/6c75a21-artifacts.json
```

## Independent Go applications

[PNGInfo](../native/pnginfo/README.md) exercises the separate Go adapter. It checks valid and malformed PNGs, a direct build and an independent expected output. The loop-variable test verifies Go 1.21 semantics even on a newer compiler. In the Linux x64 [offline test](../native/offline-png.sh), Bubblewrap provided a fresh home and cache, a private network namespace and an already installed read-only Go toolchain. The ordinary and isolated programs had the same SHA-256, `597a965fe83288a05e98e976275b8395bbbb48e3c723d086d48373ce21943eb8`. This leaves offline provisioning of Go itself untested.

The [UTF-8 counter](../native/utf8count/main.go) is a second independent Linux x64 example. The 608-byte archive produced the expected result for three Unicode code points and returned status 2 for an invalid byte. The [extended Go check](../../scripts/check_source_go.py) also rejects oversized input and a Go 1.22 integer range under the 1.21 profile. It changes a five-byte label without changing the source size or timestamp and requires fresh output. These follow-up checks ran locally after the archived suite. They exercise recompilation with a fresh project directory. ExeWiz does not yet have a persistent build cache for this profile. Review the source before building and use new output paths.

```sh
target/debug/ewiz lab pack-go research/native/utf8count/main.go Count.ewz
target/debug/ewiz lab compile-go Count.ewz --sha256 cb4309c5f90dc8d3ab26e43a78cd43fc6a3fb3a02dfab440da37744ad25530cf Count
printf 'Å雪🧭' | ./Count
# 9 bytes, 3 code points
printf '\377' | ./Count
# invalid input on stderr, exit 2
```

## Provision a compiler with the network disabled

The [offline provisioning script](../../scripts/check_offline_go.sh) uses a reviewed Linux x64 CLI, Bubblewrap, a merged /usr layout with Debian-style x86_64 libraries and the [official Go 1.27.3 Linux x64 archive](https://go.dev/dl/#go1.27.3). Fetch the archive separately. Nothing in the test downloads a compiler or changes the host installation.

```sh
scripts/check_offline_go.sh /path/to/ewiz /path/to/go1.27.3.linux-amd64.tar.gz
```

On 21 December 2026 the Linux x64 experiment used the CLI built from `814c629`. The process had only a loopback interface, no Go on its search path and an empty compiler cache. It saw the reviewed UTF-8 program, the tool archive, the CLI, a small set of utilities and system libraries. A 1 GiB temporary filesystem and a four-minute outer deadline bounded the test.

1. Before provisioning, compilation requested a Go installation and left no executable.
2. The script copied the archive into its private directory and checked the [published SHA-256](https://go.dev/dl/), `65efbc80fdc1fa2cd2631cad5b481777a68e8725f34e89f50fc6ac714e379b40`. A separate trial with an invalid archive stopped at this check.
3. After unpacking, the tool reported Go 1.27.3. Builds with empty and populated Go caches returned the expected UTF-8 result. Both executables hashed to `ac6df0eb1677fe7ff5beb5065b128507139b7119b602730334219b47cda15590`.

This is a disposable Linux developer experiment. The script supplies the compiler outside the application archive. The desktop launcher still needs its own trusted installation, isolation, update and recovery policies. The trial leaves other hosts, hostile input and cache poisoning unqualified.

## Command names in packaged apps

On 21 December 2026, we compared 14 installed Linux x64 commands with the [same candidate files used for the desktop checks](linux-menu.tsv). Each ran in a disposable profile with no external network. The runner was [ExeWiz 08bb20b](https://github.com/BatchRouter/ExeWiz/commit/08bb20bd68057354452dba884d2d00f63ba5f580). The three arguments were `--version`, `--help` and an unknown option. All 42 exit codes matched. SearchWiz and SpaceWiz returned 1 for the invalid option. The other 12 returned 2.

The [42 observations](linux-cli.tsv) preserve the original outcome. In 31 cases stdout and stderr were identical. In ten cases the packaged help or error text exposed the private filename `ewz-cli` instead of `awz`, `ewiz`, `gwz`, `mwz` or `twz`. The McpWiz version line also used `mcpwiz` instead of `mwz`. Replacing only these strings in the comparison explained all 11 differences. The acceptance check still requires an exact match.

After the fixes, the same arguments passed with identical streams and exits in 15 of 15 comparisons. We built new single-target fixtures from [ApiWiz](https://github.com/BatchRouter/ApiWiz/commit/553959b), [GrepWiz](https://github.com/BatchRouter/GrepWiz/commit/ee2908b), [McpWiz](https://github.com/BatchRouter/McpWiz/commit/0684264), [TaskWiz](https://github.com/BatchRouter/TaskWiz/commit/bd06159) and this ExeWiz checkout. Each fixture put the command under its actual private filename. The public release assets remain unchanged. The new tests compare the ordinary program and the renamed copy on each host. The Linux job also packs and runs ExeWiz through itself.

To reproduce the comparison, use [the Linux driver](../../scripts/check_cli_names.py) with a trusted command and an installer from the table. Use the actual digest from the matching row. Leave off both optional arguments to build a fresh single-target test package with a deliberately failing desktop entry.

```sh
python3 scripts/check_cli_names.py /path/to/ewiz /path/to/gwz \
  --package /path/to/GrepWiz-Setup.ewz \
  --sha256 ff6acbf2f13884f6d2458cf1a61e118d0a60c6bd78480adf23c0891a847e523c
```

The driver returns a failure for the original GrepWiz candidate because it finds the discrepancy. The [evidence check](../../scripts/test_suite_evidence.py) requires exactly one row per candidate and argument. Keep the original digests separate from any rebuilt installers.

## Foreground execution with GrepWiz

This check uses an installer containing native binaries. It tests the released application's terminal behavior separately from the source experiments. On Linux x64 the [optimized ExeWiz candidate](https://github.com/BatchRouter/ExeWiz/actions/runs/50830604982) ran the [pinned GrepWiz installer](https://github.com/BatchRouter/CoreWiz/blob/f1c61e3/scripts/ewz/candidate-SHA256SUMS) and compared it with GrepWiz 0.2.0. Use Python 3.11 or newer on Linux with procfs and process file descriptors. The [driver](../../scripts/check_terminal_linux.py) checks the package digest and uses a private profile and terminal.

```sh
python3 scripts/check_terminal_linux.py /path/to/ewiz /path/to/gwz /path/to/GrepWiz-Setup.ewz
```

| Case | Expected and observed | Direct (ms) | EWZ (ms) |
| --- | --- | ---: | ---: |
| Relative Unicode filename with spaces, literal shell characters | Match on stdout and exit 0 | 2 | 5,657 |
| Piped UTF-8 input | Match on stdout and exit 0 | 3 | 4,290 |
| No matching line | Exit 1 | 2 | 4,774 |
| Invalid regular expression | Diagnostic on stderr and exit 2 | 3 | 4,369 |

All four comparisons matched both output streams byte for byte. Ctrl+C in a private pseudo-terminal stopped the launcher and its blocked command. The first call staged the app in an empty profile. The other three reused that profile. These are single observations of different cases. The timings include package handling and process startup. They show a launch cost that needs profiling before making a speed claim. Repeat an identical workload under controlled cache conditions and time verification, staging and execution separately.

### Streaming checksum comparison

The [12 paired observations](terminal-stream.json) compare the release binaries built from the source at `a97c49e` and the change to ring 0.17.14 for the streaming SHA-256 calculation. Both versions performed the same archive, payload and working tree checks. Both used Rust 1.100.1, the default features and `cargo build --locked --release --bins`. The test ran on a Linux x64 Core i7-7600U with the powersave governor.

| GrepWiz 0.2.0, warm launch | Median elapsed | p95 elapsed | Median CPU time | Highest peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Previous build | 2,345 ms | 2,455 ms | 2,336 ms | 8,660 KiB |
| With ring | 1,416 ms | 1,594 ms | 1,412 ms | 8,876 KiB |

Median elapsed time fell 39.6% for this particular 69,351,320-byte package. Peak memory rose slightly. Both runners matched the standalone command's output and status on all measured runs. Even the faster packaged path still took over a second to search two lines. These numbers measure launch and verification overhead on one machine.

Run the [terminal check](../../scripts/check_terminal_linux.py) with Python 3.11 or later and GNU time at `/usr/bin/time`. Each runner gets one warm-up, followed by 12 alternating pairs using the same profile. The nearest-rank p95 is the slowest sample at this count. CPU time includes child processes. Peak RSS comes from GNU time for each invocation. The same script checks Unicode, literal arguments, exit codes, stream handling and Ctrl+C separately.

```sh
python3 scripts/check_terminal_linux.py /path/to/trial/ewiz /path/to/gwz /path/to/GrepWiz-Setup.ewz --baseline /path/to/previous/ewiz --metrics launch.json
```

The [separate extraction trial](target-stream.json) used the same two runners with [the target check driver](../../scripts/compare_target_checks.py). In six warm pairs per archive, median verification time fell from 392 to 268 ms for FileWiz 0.1.0, from 658 to 420 ms for BenchWiz 0.1.0 and from 529 to 342 ms for StartWiz 0.2.0. Each pair returned identical JSON. These runs verified the packages without starting their programs.

The same runner reproduced the [MCP installer inspection](mcp-installers.tsv) byte for byte for all 136 versions and 479 target records. The 16 Tally and platform sample files also retained their original digests. These are compatibility checks on the checksum change. See the [desktop study](../reports/Installer%20compatibility.md#first-launch-and-reopen) for launch outcomes and the [download check](../reports/Installer%20compatibility.md#public-download-links) for release availability.

### Removing duplicate inspection on explicit file runs

[Change 6d13e20](https://github.com/BatchRouter/ExeWiz/commit/6d13e20) moves the full inspection of a path passed to `ewiz exec --yes` under the manager lock. It eliminates the preceding inspection on that path. The app ID and interactive confirmation paths still recheck the review. The manager continues to check the archive digest, verify staged files and reject portable packages for terminal execution. The Linux tests replace an extracted companion with the wrong binary and verify recovery without saving approval.

On Linux x64, both [d47205a](https://github.com/BatchRouter/ExeWiz/commit/d47205a) and the new revision used Rust 1.100.1 and `cargo build --locked --release --no-default-features --bin ewiz`. Each command searched identical piped UTF-8 bytes through the same GrepWiz package and matched the direct CLI. Use the driver above with `--baseline /path/to/previous/ewiz` to repeat. The two builds shared a temporary profile. After one excluded warm-up each, the test alternated order on each pair.

| Revision | Six warm observations in ms | Median in ms |
| --- | --- | ---: |
| d47205a | 4483.168, 4442.638, 5205.453, 4383.118, 4429.300, 4447.682 | 4445.160 |
| 6d13e20 | 2934.020, 2578.887, 2837.534, 2760.848, 2520.913, 2621.796 | 2691.322 |

The median fell 39.5% for this one packaged command. A warm launch still takes seconds. This limited comparison cannot support a general speed ranking. The next measurement should separate decompression, digest checks and host startup.
