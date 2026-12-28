# Research: one .ewz that runs natively on every machine

Start with [Compiler qualification and language support](reports/Compiler%20qualification%20and%20language%20support.md) for what works today, which compilers to reuse and what to test next. The [83-case qualification catalog](reports/EWZ%20platform%20qualification.md) drives the lab. Read the [test results and reproduction steps](results/README.md) or inspect the [six-host network and frame measurements](results/README.md#network-checks-on-six-hosts).

Start with the [C++ reference goal](reports/Orbit%20C++%20qualification.md) and its [83-case checklist](reports/Orbit%20case%20checklist.md).

The [C++ experiment](reports/Native%20mobile%20builds.md) builds [Orbit Lab](../tests/orbit/README.md) from the same source package on Linux, Windows, macOS, Android and iOS. The guide separates build checks, virtual-device tests and physical installation.

The [installer study](reports/Installer%20compatibility.md) covers 136 releases across 20 projects. Its [per-release matrix](results/installer-matrix.tsv) records package digests, extracted targets and Linux checks. It tracks the existing native payload and web formats separately from compiler tests.

The [versioned installer index](results/versioned-installers.tsv) lists all 136 files. For each one, the [source inventory](results/installer-inputs.tsv) identifies the release assets used to build it. See [how to reproduce the collection and query it through McpWiz](reports/Installer%20compatibility.md#finding-a-specific-installer).

The [Linux network measurements](results/README.md#language-network-checks-on-linux-x64) include a successful response and a truncated response for eight languages. The [McpWiz catalog](results/mcp-catalog-linux.json) records which operations an agent can discover for each project under the default local permissions.

## Keep an offline copy

Open the [ExeWiz CI runs](https://github.com/BatchRouter/ExeWiz/actions/workflows/ci.yml) and choose a successful build that includes the `ExeWiz-Research` artifact. Download and unpack it to get `ExeWiz-Research.zip`. Build artifacts expire after seven days. The release workflow also stages this ZIP alongside the installers and lists its digest in `SHA256SUMS`. Older releases lack this download.

The [release check](../scripts/stage_release.py) compares every source file with the checkout, the handbook with the kit manuals and all 16 sample digests with their SDK records. It rejects missing files, unrecognized entries and mixed revisions.

To build it locally from a clean ExeWiz checkout, install the [build dependencies](../packaging/README.md) and the manual packages with `python -m pip install --require-hashes -r packaging/requirements.txt`. Run these commands at the repository root. On Windows use the path to `ewiz.exe`.

```sh
cargo build --locked --bins
python3 scripts/export_research.py target/debug/ewiz dist/ExeWiz-Research.zip
```

The [exporter](../scripts/export_research.py) includes the committed source tree, all research and SDK files, `ExeWiz-Manual.html` and 16 source-only EWZ samples. It checks every generated sample against the committed SDK checksums and prints the ZIP digest. Choose a new output filename for each export.

Unzip the archive and open the handbook in a browser. Use the development runner to open `samples/suite/Suite-rust.ewz` and select **Run all tests**. The smaller counter is in `samples/tally/Tally-rust.ewz`. See [language requirements](../sdk/conformance/README.md). The archive excludes installed compilers, the runner binary and historical installers.

## Compiler studies

| Decision | Technical notes |
| --- | --- |
| Which projects and systems to prioritize | [Developer demand](research_notes/Compiler%20qualification%20and%20language%20support/languages-demand.md), [language and host feasibility](research_notes/Compiler%20qualification%20and%20language%20support/languages-feasibility.md) |
| Which compilers to reuse | [Systems languages](research_notes/Compiler%20qualification%20and%20language%20support/compilers-systems.md), [managed languages](research_notes/Compiler%20qualification%20and%20language%20support/compilers-managed.md), [dynamic languages](research_notes/Compiler%20qualification%20and%20language%20support/compilers-dynamic.md), [portable source](research_notes/Compiler%20qualification%20and%20language%20support/compilers-portable.md), [compiler infrastructure](research_notes/Compiler%20qualification%20and%20language%20support/compilers-infrastructure.md) |
| How to check a build | [Language semantics](research_notes/Compiler%20qualification%20and%20language%20support/test-semantics.md), [native loading and ABI](research_notes/Compiler%20qualification%20and%20language%20support/test-abi.md), [offline builds and distribution](research_notes/Compiler%20qualification%20and%20language%20support/test-builds.md) |
| How to check an application | [OS services and networking](research_notes/Compiler%20qualification%20and%20language%20support/test-services.md), [graphics, input, audio and performance](research_notes/Compiler%20qualification%20and%20language%20support/test-graphics.md) |

## Independent programs and the first Go experiment

[Sum in Rust, C, C++ and Go](native/sum/README.md) compares one command-line application built by four native compilers. All [24 language and host pairs](results/8d2514a-sum.json) passed the same input and output checks. On Linux x64 all four EWZ builds matched direct builds byte for byte, including a repeat without network access. The [results](native/sum/linux-x64.json) record the exact input and output digests. The [Linux loader study](native/sum/README.md#which-libraries-did-linux-actually-load) compares ELF metadata with running children.

[PNGInfo](native/pnginfo/README.md) and the [UTF-8 counter](native/utf8count/main.go) use the separate Go developer command. [Run PNGInfo offline on Linux x64](native/offline-png.sh) with an existing Go installation.

[Native execution for ExeWiz](reports/Native%20execution%20for%20ExeWiz.md) describes the first experiment. On 21 December 2026, six hosts compiled the same 631-byte source package into local programs and ran them. The package contained Go source and a manifest. The test used the installed Go compiler and a fixed fixture. [Raw host results](native/host-runs.json) · [Test code](native/probe.go)

The current research target excludes embedded executables, emulation, interpreters and WebAssembly. The earlier Wasmtime proposal and the [startup comparison](launch.md) remain here as background. Existing ExeWiz formats continue to support native payloads, Lua, WASI and web apps.

The [independent C# program](native/sum/README.md#an-offline-c-build) extends Sum to a fifth language. With .NET 10 Native AOT packs already present, the Linux x64 build passed offline. The direct and EWZ executables produced the same answers but had different digests.

## SDK and host qualification

[Testing native EWZ applications](reports/Testing%20native%20EWZ%20applications.md) lists the checks for each language, OS and CPU. The [Tally lab](../sdk/conformance/README.md) runs one source package per binding through the same desktop, terminal, image and audio checks.

| Research question | Technical notes |
| --- | --- |
| Which code can be compiled on the destination? | [Compiler inputs](research_notes/Native%20execution%20for%20ExeWiz/compilers.md), [language profiles](research_notes/Native%20execution%20for%20ExeWiz/languages.md), [platform requirements](research_notes/Native%20execution%20for%20ExeWiz/platforms.md) |
| What proves that the program works? | [Functions and calculations](research_notes/Testing%20native%20EWZ%20applications/semantics.md), [graphics and audio](research_notes/Testing%20native%20EWZ%20applications/media.md), [release qualification](research_notes/Testing%20native%20EWZ%20applications/qualification.md) |

## Native-source checklist

Build one reviewed source archive per app and use each host's native toolchain. Keep compiler packs separate from the app. An app that needs an interpreter, translation or embedded executable belongs to a different profile.

- [x] Compare fixed source fixtures on six OS and CPU combinations. Record Java gaps and runtime dependencies separately.
- [x] Compare [independent Go programs](results/README.md#independent-go-applications) with expected outputs. Verify an isolated Linux rebuild using a preinstalled toolchain.
- [x] Run all eight variants in native windows on Linux x64, Windows x64 and macOS ARM64. Preserve software renderer names and raw frame intervals.
- [x] On Linux x64, [provision Go offline](results/README.md#provision-a-compiler-with-the-network-disabled) from a pinned archive and verify that an invalid archive is rejected. Compare cold and warm builds in a temporary environment.
- [ ] Repeat on clean computers across all target systems. Integrate trusted provisioning into the launcher, restrict build permissions and check the actual child architecture and loaded dependencies.
- [ ] Repeat launch through a verified cache. Change one input at a time, interrupt the build and recover without losing user data. Check OS signing, first launch and updates on clean accounts.
- [x] Compile and run independent Rust, C, C++ and Go programs from reviewed source on Linux x64. Compare direct builds, malformed input, diagnostics and offline behavior.
- [x] Repeat the [independent four-language comparison](native/sum/README.md#four-programs-on-six-native-hosts) on all six hosts. Check the original ZIP digests and record differences in executable bytes.
- [x] Compile and run an independent [C# program](native/sum/main.cs) offline on Linux x64. Compare two native executables on 25 cases each and three foreground runs. Keep [both output digests](native/sum/csharp-linux-x64.json).
- [x] Repeat independent C# checks on all six hosts. [Five compiler profiles](native/sum/README.md#five-programs-on-six-hosts) now pass the same command-line tests on both architectures of all three systems.
- [ ] Exercise the full shared SDK contract in each language. Resolve the two Java gaps. Trial Zig and Dart with the same acceptance tests.
- [x] Run all 46 available profiles in both modes on [six hosts](https://github.com/BatchRouter/ExeWiz/actions/runs/50834013820). Keep the two unavailable Java targets visible.
- [x] Add a [local TCP and HTTP fixture](../sdk/conformance/README.md#test-networking-in-the-selected-language) to all eight language samples. Check a complete response and a truncated body independently.
- [ ] Extend the language tests to DNS, TLS, redirects, interrupted transfers and reconnection. Exercise language-specific rendering, accessibility, audio routing, permission changes and real GPUs against the catalog.

## Suite records available offline

Read the [goal and checklist](suite/goal.md), [20-project audit](suite/audit.md), [published release ledger](suite/published.md) and [candidate list](suite/candidates.md) without a second checkout. The [packaging guide](suite/packaging.md) describes how to rebuild the installers. The [Linux desktop results](results/linux-menu.tsv) cover both launch paths for 14 apps, with the published StartWiz bootstrap checked separately. See the [method and limits](reports/Installer%20compatibility.md#linux-desktop-shortcuts) and the [42 direct and packaged terminal comparisons](results/README.md#command-names-in-packaged-apps).

The [performance study](suite/benchmarks.md) includes the [driver](suite/compare.py) and [raw observations](suite/cli-linux-x64.json). Keep the workload, versions and host with any speed comparison. The [mount inspector](suite/mount-inspector.md) shows how a native app uses the CoreWiz libraries.

The [desktop study](reports/Installer%20compatibility.md#first-launch-and-reopen) includes results for all six hosted targets, including the Windows failures. Its [installer driver](suite/check_install.py), [window checks](suite/desktop.py) and [Windows renderer experiment](suite/software_graphics.py) are available offline.

These 28 records come from [CoreWiz b9b13f2](https://github.com/BatchRouter/CoreWiz/tree/b9b13f230340112d6d13930b71ea4bb2deb8dd27) under its [Apache 2.0 license](suite/CoreWiz-LICENSE). They capture the state on 21 December 2026. CoreWiz maintains the [live checklist](https://github.com/BatchRouter/CoreWiz/blob/codex/wiz-release-audit/.fleet/wiz-goal.md). With both repositories checked out side by side, run `python3 scripts/snapshot_suite.py ../CoreWiz --check` from ExeWiz to reproduce the [snapshot](../scripts/snapshot_suite.py) and verify every file. The [combined headless and desktop workflow](../.github/workflows/native-source.yml) lives in ExeWiz.

The [HashWiz follow-up](results/README.md#hashwiz-file-checksum-trial) includes the comparison script and raw measurements from the Linux SHA-256 trial.

## Earlier research

| File | What it holds |
| --- | --- |
| [plan.md](plan.md) | The plan: problem, architecture, SDK, build pipeline, security, roadmap, risks and open decisions |
| [capabilities.md](capabilities.md) | Everything a native exe can do, how the portable format does each natively, and its status |
| [prior-art.md](prior-art.md) | Systems that already "run everywhere", open-source projects to study, papers, per-language toolchains |
| [findings.md](findings.md) | Measured speed, language readiness, GPU gaps, signing rules, embedding Wasmtime, interfaces to adopt, developer workflow, history and security |
| [sources.md](sources.md) | Every source used, and what still needs checking |

Plan written 2026-12-19. First local timing run on 2026-12-21. The working copy with diagrams is a Claude doc; these files are the version kept with the code.
Facts from sources are linked in [sources.md](sources.md); anything not yet checked is marked as such.
