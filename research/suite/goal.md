# Wiz suite goal and release checklist

Snapshot of [CoreWiz 585c060](https://github.com/BatchRouter/CoreWiz/blob/585c0603ec9f2788f6d0fc82b35c16085857940c/.fleet/wiz-goal.md) on 21 December 2026. Links point to local copies where available. Run commands from CoreWiz.

Updated 21 December 2026. Start here after a handoff. The [suite audit](audit.md) covers each repository. The [release ledger](published.md) covers each published tag. Keep the [earlier rollout record](https://github.com/BatchRouter/CoreWiz/blob/585c0603ec9f2788f6d0fc82b35c16085857940c/.fleet/wiz-suite.md) intact.

## Reusable goal

> Make every Wiz product easy to install, open and automate on every system it supports. Begin in CoreWiz. Read this checklist, repositories.json, the current shared instructions and each affected project's guidance. Check the real checkouts, open changes, release tags, asset digests and CI before assuming an item is still open or complete. Preserve in-flight work, user settings, signatures, historical tags and release assets. Work in each owning repository. Use reviewed promotion and release paths.
>
> Start with observable behavior. A user can download a verified installer, double-click the application to get a useful native window, or run its EWZ from a terminal with normal arguments, streams and exit codes. A TUI may remain the main interface. Document the separately supported desktop, terminal and agent operations. Keep one recognizable README structure and link only to files that actually exist. Benchmark the job users care about. Say which option was fastest only when reproducible, comparable measurements justify the claim.
>
> Develop ExeWiz toward one portable, versioned source package per application. On each supported computer, build the same reviewed input into a local native program. Keep existing precompiled installers working during this research. For the new native profile exclude bundled application executables, WebAssembly, emulation, interpreters and hidden fallback to a runtime. Start with one shared SDK contract and thin bindings. Use one sample app implemented independently in each language, one set of expected results and a separate real application to challenge the design.
>
> Exercise every supported language on native Windows, macOS and Linux, each on x64 and ARM64 where available. Record what was actually tested. A build, an extracted package, a working terminal command, a rendered desktop and a working hardware device are separate results. Treat an unavailable target as untested. Extend the test matrix when another OS or language gains an adapter.
>
> Install the latest compatible Wiz releases for the local user. Configure McpWiz with explicit trusted executables and narrow permissions. Prove real tool calls work. Keep development builds distinguishable from releases. When a task is blocked, record the specific reason, the evidence needed to clear it and the next independent task. Continue with the highest-impact unfinished work. Update this checklist with commit, run, artifact or release evidence after each milestone. Finish only when every applicable acceptance check has evidence or the owner has explicitly revised the scope.

## Current stopping points

| Question | Evidence on 21 December 2026 | Next proof needed |
| --- | --- | --- |
| Can one source archive run on six systems? | Yes for the reviewed samples. The [six-host experiment](https://github.com/BatchRouter/ExeWiz/actions/runs/50834013820) produced 34 native profiles, 12 runtime profiles and two unavailable Java targets in both modes. | Repeat Linux offline Go provisioning on clean computers and integrate it with the launcher. |
| Can a user double-click the app? | The Linux handler requests approval for reviewed samples. Software-rendered windows passed on all six native hosts. | Verify file association, signature and first use on clean Windows and Mac desktops. Test devices separately. |
| Can users download an installer today? | Three of 136 release records contain an EWZ. Local candidates exist for all 17 native apps. The existing installers carry prebuilt applications. | Qualify the exact candidate bytes and publish through reviewed releases. Use separate archives for the 84 immutable releases that lack EWZ. |
| Can agents use the tools? | A fresh Codex app server discovered all 15 read-only tools. A separate client matched all 20 project guides to the tool list and found 13 installed backends. | Repeat with the promoted server and qualify Windows-only actions. |

## Resume in this order

1. Check current revisions and open reviews for [ExeWiz #17](https://github.com/BatchRouter/ExeWiz/pull/17), [McpWiz #25](https://github.com/BatchRouter/McpWiz/pull/25) and [StartWiz #81](https://github.com/BatchRouter/StartWiz/pull/81). Resolve any failed OS jobs before publishing. ExeWiz #17 includes work from #16. Check ancestry before merging either.
2. Run `python3 scripts/ewz/audit.py --repos ..` from CoreWiz for sibling clones. Use `--repos projects` for the standard nested layout. Refresh the release ledger with `--refresh` and review the diff. Recheck coverage after every publication.
3. Pick an unchecked item. Record the repository, exact candidate revision and targeted tests. Keep local, hosted and published evidence distinct. Move completed work through feature PR → dev → test → main where those branches exist, then tag the reviewed release commit using the repository version. Require the applicable checks and approvals. Never force-push or retag.
4. To reproduce an installer, use the [packaging guide](packaging.md). To reproduce the source experiment, follow the [Tally lab](https://github.com/BatchRouter/ExeWiz/blob/codex/ewz-terminal/sdk/conformance/README.md). Keep a failed candidate out of download links.

## Inventory, presentation and performance

- [x] Reconcile all 20 independent repositories with the [inventory](repositories.json). Check branch and local edits before changing each project.
- [x] Audit 136 releases, including 25 previews. Compare 77 selected payloads against publisher checksums and GitHub's asset digests. See the [tag ledger](published.md).
- [x] Align all 20 candidate READMEs to Install, Quick start, Features, Research and benchmarks, Build from source, The Wiz family and License. Remove missing TaskWiz downloads and correct unchecked StartWiz choices.
- [ ] Land the README changes, recheck default branches, verify site and guide parity, and anonymously open each advertised download and checksum.
- [x] Make the historical offline link generator verify that the release and all requested files are published before writing. Regression tests cover missing assets and unchanged files.
- [x] Add TaskWiz and update 11 version pins in [StartWiz 22c09c4](https://github.com/BatchRouter/StartWiz/commit/22c09c4). Verify 133 asset names and checksum entries for 18 projects. Run 36 Node tests and 41 Rust tests. Refresh nine Scoop manifests.
- [ ] Promote and publish the refreshed catalog. Compare the website, desktop, terminal, scripts, package managers and McpWiz install plan against identical released versions and CPU coverage.
- [x] Record a primary workload and comparison method or release risk for each product in the [product audit](audit.md).
- [x] Run [three local comparisons](benchmarks.md) with 30 measured trials per command. GrepWiz led the literal search median. The GNU tools led the SHA-256 and copy medians.
- [ ] Compare equal answers on the same fixtures, options, system, power mode and cache state. Retain raw data, versions, median, p95, sample count, peak memory and failure rates. Separate first build, cold start, warm start and useful work.
- [ ] Promote only supported speed claims to the README, website and release notes. Include the winning workload, versions, date and source. If a competitor wins, profile the bottleneck, improve the implementation and repeat.

## Installer and application acceptance

- [x] Build local EWZ candidates for the 16 native app releases plus StartWiz. Check 69 target trees, including Windows-only previews. Install 14 Linux x64 candidates in disposable profiles and run their terminal help through the foreground runner. [Packaging details](packaging.md)
- [x] Verify that the 16 hosted packages match the [local digests](candidate-SHA256SUMS). Launch 13 Linux x64 package windows on fresh virtual displays. Exercise TaskWiz separately with the demo flag to avoid live process data.
- [x] Verify [63 native install and removal paths](audit.md#six-native-hosts) again in [run 50847554461](https://github.com/BatchRouter/CoreWiz/actions/runs/50847554461) across six hosts, including the 60 supported terminal help commands. The three Windows-only previews have no CLI assertion.
- [x] Add a [first launch and reopen check](packaging.md#check-the-desktop-entry-twice) to the six-host install workflow. Include the separately published StartWiz setup. Count only app-owned windows from disposable profiles and require normal exit before relaunch.
- [x] Observe two launches, normal close and removal for [47 app and host combinations](https://github.com/BatchRouter/CoreWiz/actions/runs/50872440453) on Linux and macOS. The Windows jobs had 19 timeouts and three pairs of undersized windows. None counts as a verified Windows desktop.
- [ ] Run the real desktop entry of every installer on every declared target. Verify correct icon, first useful window, keyboard navigation, scaling, dark/light themes, file picker, cancellation, close and reopen. Keep process, shell and disk tests on disposable data and accounts. Use TaskWiz demo mode.
- [ ] Verify first install, double-click association, upgrade with existing settings, damaged download, denied permission, offline behavior, rollback, clean removal and reinstall. Preserve user data and prior file associations.
- [x] On Linux x64 compare the [optimized ExeWiz CLI](https://github.com/BatchRouter/ExeWiz/actions/runs/50830604982) running the pinned GrepWiz candidate with the installed command. Check literal arguments, Unicode filenames with spaces, relative paths, piped input, both output streams, exits 0, 1 and 2, repeated launch and Ctrl+C in a private terminal. In a [separate comparison](https://github.com/BatchRouter/ExeWiz/blob/7a5e2bf/research/results/README.md#removing-duplicate-inspection-on-explicit-file-runs), removing a duplicate inspection reduced median warm launch from 4,445 to 2,691 ms across six paired Linux x64 runs. Check other packages before generalizing.
- [ ] Check CLI/TUI invocation through EWZ with spaces, Unicode, redirected stdin, stdout/stderr separation, nonzero exits, Ctrl+C, working directory and repeated launches. Supply explicit commands for the three Windows GUI previews if supported. Test macOS companion access to bundled resources.
- [x] Package the documentation, gallery, crate viewer and archived portals. Verify [23 offline entries and 153 HTML pages](audit.md#historical-installers). Keep the original crates and design packages available separately.
- [x] Match all 136 public tags to [local EWZ files](candidates.md). Verify the three existing StartWiz setups without executing them. Test extraction for the other 117 archive builds and install, check each command or web entry and remove all 98 Linux-compatible archives in disposable profiles.
- [x] On Linux x64 build the [native CoreWiz example](mount-inspector.md) independently of the source viewer. Compare a local EWZ and direct CLI, open the window, change the type, reset, resize and close. See [the package evidence](audit.md#native-corewiz-example).
- [ ] Repeat the example on Windows and macOS. Qualify Windows-only historical previews on Windows x64.
- [x] Rebuild the 16 current pinned installers and the three resource installers from staged downloads. Compare the bytes with the candidate index. Run the new [GrepWiz packaging check](https://github.com/BatchRouter/GrepWiz/actions/runs/50844025374) on four native targets. Follow the [workflow audit](audit.md#release-workflow-checks) for the other candidates.
- [ ] Integrate packaging into each release workflow. Fail closed on missing targets, incorrect architecture, missing notices, digest mismatch, stale version or absent desktop or CLI entry. Test clean and upgrade installs from the exact published bytes. Add integrity manifests and verified publisher identity where available.
- [ ] Publish verified installers for current supported versions. For immutable historical releases use a separate indexed collection tied to the exact original tag and digest. For each historical version, record missing platforms and genuine packaging blockers. Never relabel a newer binary as an older build.
- [ ] Verify release downloads anonymously, recompute checksums, compare exact asset names, validate URLs and update the ledger. Local files and CI artifacts do not count as published installers.

## Native execution and SDK

- [x] Review existing research. Keep the [native execution paper](https://github.com/BatchRouter/ExeWiz/blob/codex/ewz-terminal/research/reports/Native%20execution%20for%20ExeWiz.md) and [qualification paper](https://github.com/BatchRouter/ExeWiz/blob/codex/ewz-terminal/research/reports/Testing%20native%20EWZ%20applications.md) with the source.
- [x] Run a single 631-byte Go fixture on [six native hosts](https://github.com/BatchRouter/ExeWiz/actions/runs/50813590065). Run [24 initial behavior checks](https://github.com/BatchRouter/ExeWiz/actions/runs/50815725874) for C, C++, Go and Rust.
- [x] Create eight source-only Tally packages. On Linux x64 verify transitions, failure paths, storage, text bytes, RGBA and PCM. Compare eight windows on an isolated display. C, C++, C#, Go, Java and Rust used native output. Python and JavaScript still used their runtimes.
- [x] Check [six native hosts at 069b597](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730). Compare all 48 source digests. Check native format and CPU, child results and error behavior. Java lacks a matching GraalVM Community JDK 25 download for Windows ARM64 and Intel macOS. Leave those cells open.
- [ ] Record all compiler and linker identities and actual linked dependencies. Add native Python and JavaScript only where the chosen toolchain satisfies the documented language contract. Qualify Java on the two unavailable targets. Repeat through the desktop on each supported OS. Linux containers alone cannot supply macOS or Windows kernels.
- [x] Compare [Sum in four languages](https://github.com/BatchRouter/ExeWiz/tree/8d2514a/research/native/sum) with direct builds on Linux x64 and ARM64 and Windows x64 and ARM64. Each program ran 25 input cases on both builds and three foreground checks. Repeat offline on Linux x64. Keep executable hashes separate from behavioral outcomes.
- [ ] Extend common tests for numeric oracles, malformed text, paths, errors, concurrency and cancellation. Check image decoding, GPU device loss, input methods, accessibility, audio playback, device changes, suspend and battery on physical machines.
- [ ] Define a versioned manifest, dependency and SDK compatibility rules, target capabilities, deterministic output contract and explicit unsupported-feature errors. Decide on additional language adapters from real workloads. Split an SDK repository only for a demonstrated independent release or maintenance need.
- [x] Compare [PNGInfo](https://github.com/BatchRouter/ExeWiz/tree/1a766ed/research/native/pnginfo) with a direct Go build on [all six native hosts](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453). Compile a separate 1,350-byte archive through an explicit developer command. Verify a real PNG decode, transparency, malformed input, diagnostics and exit codes. Keep automatic opening disabled for this profile.
- [x] Compile and run PNGInfo on Linux x64 in a [fresh offline profile](packaging.md#test-a-source-build-without-network-access) with a read-only Go installation. Match the ordinary binary digest with an empty build cache.
- [x] Compile the 12 [compiler studies](https://github.com/BatchRouter/ExeWiz/blob/58af0f4/research/README.md) and their evidence into the ExeWiz handbook. Verify all local links, offline search, source anchors and a byte-for-byte result download.
- [x] Provision Go 1.27.3 on Linux x64 inside a disposable namespace without a visible compiler or internet access. Check the missing-tool diagnostic, reject a damaged kit and match the cold and warm executable digests for the UTF-8 counter.
- [ ] Prove offline compiler provisioning, resource limits, restricted build permissions, verified dependency provenance, trusted cache invalidation and recovery before accepting third-party source.
- [ ] Qualify desktop signing, notarization and file-origin rules. Validate locally compiled programs on clean standard-user accounts. Document remaining restrictions per OS. Do not claim universal native support from fixture success.

## Platform test app

- [x] Put the [83-case catalog](https://github.com/BatchRouter/ExeWiz/blob/cb80d13/research/reports/EWZ%20platform%20qualification.md) in the app. Track language, host, window, device, permission and future lab checks separately. Filter by area, text or outstanding status.
- [x] Run all eight Suite packages on a private Linux x64 display at [cb80d13](https://github.com/BatchRouter/ExeWiz/tree/cb80d13). The six compiled variants passed 27 checks each, and the two runtime variants passed 26. The renderer used Mesa llvmpipe. Check the actual menu entry and repeat Run all tests twice. The desktop reports frame intervals, build time and per-test outcomes.
- [x] Verify and archive 46 [six-host headless reports](https://github.com/BatchRouter/ExeWiz/actions/runs/50829000359) after correcting macOS TCP stream handling. Check all 1,046 successful results against the expected host and package digest.
- [x] Verify and [archive](https://github.com/BatchRouter/ExeWiz/tree/58af0f4/research/results) the [three desktop jobs](https://github.com/BatchRouter/CoreWiz/actions/runs/50830745753), six headless jobs and local desktop run at 814c629. The 78 profiles recorded 1,902 passing observations. Software rendering and host network probes leave hardware and binding tests open.
- [x] Run the [combined ExeWiz workflow](https://github.com/BatchRouter/ExeWiz/actions/runs/50834013820) at d47205a. Verify all 92 [archived reports](https://github.com/BatchRouter/ExeWiz/blob/7a5e2bf/research/results/d47205a.json) against their original hashes, case IDs and fixture packages. The two modes passed 2,276 repeated checks. Java remains open on Intel macOS and ARM64 Windows.
- [x] Confirm the frame sampling fix in [two full reruns](https://github.com/BatchRouter/ExeWiz/blob/65820b1/research/results/README.md). Check source hashes, all 92 per-profile results and a deliberately delayed Linux window. Install the tested Linux development build separately as `ewiz-next`.
- [x] Run [N12](https://github.com/BatchRouter/ExeWiz/tree/e415a53/sdk/conformance) in all eight Linux x64 headless programs. Each program opened its own TCP connection and returned an eight-byte HTTP body, then rejected a seven-byte reply with status 2. Check the [new host run](https://github.com/BatchRouter/ExeWiz/actions/runs/50865394725) before extending this result to other systems.
- [ ] Turn the remaining catalog rows into automated fixtures or documented physical tests. Prioritize DNS and TLS in each language, offline compiler delivery, accessibility, real audio and device changes. Require explicit permission for sensitive devices or outside services.

## Local setup and agent access

- [x] Install the newest Linux-compatible releases for this workstation. Check all 14 command versions. Keep CoreWiz source packages, DocWiz manuals and DesignWiz resources local. FileWiz, KeyWiz and ShellWiz have Windows-only releases.
- [x] Register the tested McpWiz build in Codex separately from the released binary. Verify 15 read-only tools, 13 available Linux backends, independent hashes for all 20 README files, a content search, a dry-run install plan and rejection outside the workspace.
- [x] Test the installed McpWiz build with an independent Python MCP client. Verify isolated writes, ZWZ, ZIP, 7z and TAR.GZ round trips, read-only calls, local HTTP allowlists, demo processes, package inspection, missing backends and workspace bounds. Refresh the [integration tests](https://github.com/BatchRouter/McpWiz/pull/25) with current release pins.
- [x] Use a [fresh Codex app server](https://github.com/BatchRouter/McpWiz/blob/83993db/tests/e2e/codex_discovery.py) to verify the exact 15-tool read-only catalog. Check missing, extra and malformed tools, duplicate and absent registrations and discovery errors. Repeat the independent 20-file hash and scope checks.
- [x] Match each operation to one project in the [McpWiz development build](https://github.com/BatchRouter/McpWiz/tree/83993db). Test the read-only, write, process and local HTTP configurations. Check discovery when executables are missing. Verify that package extraction never runs the target and that the workspace files stay unchanged.
- [ ] Repeat discovery against the promoted McpWiz release. Test Windows desktop controls separately.
- [ ] Verify every app's supported operations are discoverable through typed MCP tools or documented as guide-only. Cover missing executables, unsupported OS, permission denial, cancellation, timeouts, output bounds, protocol compatibility and upgrade discovery.
- [x] Open all 14 installed Linux application windows on a private display. Verify both EWZ file types resolve to ExeWiz and opening the Rust sample through the desktop requests permission to build.
- [ ] Recheck all installed versions after upstream releases. Keep release candidates opt-in.

- [ ] Resolve the [Windows launch failures](https://github.com/BatchRouter/CoreWiz/actions/runs/50872440453) on both architectures. Record [software rendering](packaging.md#windows-software-rendering) separately and require the unmodified installer on a supported desktop before claiming a pass.

## Evidence required before closing an item

Record the product and version, source commit, host OS and CPU, exact command or UI action, expected and actual result, link to raw evidence, known limits, and next action for any gap. Omit credentials, user files and private process data. Preserve failures and mark replaced evidence with the newer revision. The checkboxes above describe only the stated milestone.
