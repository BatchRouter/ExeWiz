# Wiz product audit

Snapshot of [CoreWiz b9b13f2](https://github.com/BatchRouter/CoreWiz/blob/b9b13f230340112d6d13930b71ea4bb2deb8dd27/docs/wiz-audit.md) on 21 December 2026. Links point to local copies where available. Run commands from CoreWiz.

21 December 2026 • [Goal and checklist](goal.md) • [All 136 releases](published.md) • [Candidate index](candidates.md) • [Packaging instructions](packaging.md)

All 20 candidate READMEs share seven top-level sections. Of the 17 native apps, 14 ship Linux x64 builds and three ship Windows previews only. The other three projects distribute libraries, design resources or documentation. StartWiz alone has an EWZ attached to its current release. The other 16 installers below are local candidates.

## What was measured

The release audit compared 77 selected assets with both the published SHA-256 files and GitHub asset digests. The selection covers 63 native archives, eight StartWiz assets, two CoreWiz crates, three DesignWiz packages and one DocWiz ZIP. It excludes alternate installers and duplicate archive formats. The latest published version includes previews where indicated.

ExeWiz 0.5.1 packed and extraction-tested 69 target trees. On Linux Mint 22.3 x64 all 14 native releases reported the expected CLI version and opened a named window on a private Xvfb display. TaskWiz used simulated processes. Separately, each of the 14 candidate packages installed in a disposable profile and returned help through the [foreground runner](https://github.com/BatchRouter/ExeWiz/actions/runs/50815725070). A window title establishes that the window opened. It says nothing about whether every action works.

The package column counts verified target trees. Four targets means Windows and Linux x64 plus both Macs. Six adds Windows and Linux ARM64. One means Windows x64 only. Each desktop app needs a clean-user launch and the workload below on each target before release. The last column names a test to run, without asserting a speed ranking.

| Product and release | Linux command | Package | Priority workload and remaining risk |
| --- | --- | --- | --- |
| [ApiWiz](https://github.com/BatchRouter/ApiWiz/releases/tag/v0.2.0) 0.2.0 | awz | 4 | Compare response bytes and latency with curl on the same local server. Check collection variables and redaction. |
| [BenchWiz](https://github.com/BatchRouter/BenchWiz/releases/tag/v0.2.0) 0.2.0 | bwiz | 4 | Measure timing overhead with an empty command. Compare cached reads and synced writes separately. |
| [CopyWiz](https://github.com/BatchRouter/CopyWiz/releases/tag/v0.5.0) 0.5.0 | cwz | 6 | Compare identical small-file and large-file trees against platform copy tools. Verify bytes, metadata, cancellation and resume. |
| [CoreWiz](https://github.com/BatchRouter/CoreWiz/releases/tag/v0.3.0) 0.3.0 | Rust crates | Library | Source packages for wiz-ui and wiz-mounts. Build consumers at the pinned revision and measure frame cost and mount discovery separately. |
| [DesignWiz](https://github.com/BatchRouter/DesignWiz/releases/tag/v0.6.0) 0.6.0 | Offline gallery | Resources | The 263-icon check and CoreWiz parity tests passed. Measure local gallery first render and verify offline fonts. |
| [DiskWiz](https://github.com/BatchRouter/DiskWiz/releases/tag/v0.2.0) 0.2.0 | dwz | 4 | Check deterministic GPT offsets and time to plan with disposable images. Never use a real drive as a write fixture. |
| [DocWiz](https://github.com/BatchRouter/DocWiz/releases/tag/v0.2.1) 0.2.1 | Offline guide | Resources | Check saved links and offline navigation. Measure time to locate an example. Reconcile install instructions with published assets. |
| [ExeWiz](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.5.1) 0.5.1 | ewiz | 6 | Keep a standalone bootstrap kit. Measure verify, extract, build and first interaction separately. Terminal exec and the source lab require newer code. |
| [FileWiz](https://github.com/BatchRouter/FileWiz/releases/tag/v0.1.3) 0.1.3 preview | Windows only | 1 | Compare first useful directory view with Explorer. Verify Unicode renames, undo and metadata in a disposable tree. |
| [GrepWiz](https://github.com/BatchRouter/GrepWiz/releases/tag/v0.2.0) 0.2.0 | gwz | 4 | Compare matching lines with ripgrep at identical ignore, encoding and case settings. Verify replacement preview. |
| [HashWiz](https://github.com/BatchRouter/HashWiz/releases/tag/v0.2.0) 0.2.0 | hwz | 4 | Verify identical checksums before comparing the same algorithm with system tools. Report threads and file sizes. |
| [KeyWiz](https://github.com/BatchRouter/KeyWiz/releases/tag/v0.1.3) 0.1.3 preview | Windows only | 1 | Measure editor launch and shortcut validation in an isolated profile. Verify rollback and shortcut conflicts. |
| [McpWiz](https://github.com/BatchRouter/McpWiz/releases/tag/v0.3.0) 0.3.0 | mwz | 6 | Compare direct commands with MCP round trips. Recheck the new tool schemas against promoted binaries. |
| [SearchWiz](https://github.com/BatchRouter/SearchWiz/releases/tag/v0.4.4) 0.4.4 | srw | 4 | Compare cold indexing, incremental updates, query latency and database size with the prior release. Verify old indexes survive upgrades. |
| [ShellWiz](https://github.com/BatchRouter/ShellWiz/releases/tag/v0.1.13) 0.1.13 preview | Windows only | 1 | Installer uses ShellWiz-Preview.exe. Measure first usable taskbar and crash recovery on a disposable account. Leave the login shell alone. |
| [SpaceWiz](https://github.com/BatchRouter/SpaceWiz/releases/tag/v0.6.4) 0.6.4 | swz | 4 | Match apparent-size semantics with du. Verify hard links, mounts, denied directories and cancellation before ranking. |
| [StartWiz](https://github.com/BatchRouter/StartWiz/releases/tag/v0.2.14) 0.2.14 | startwiz | 6 | Existing setup ships only the desktop. The [candidate](https://github.com/BatchRouter/StartWiz/pull/81) bundles the picker, adds TaskWiz and updates 11 product pins. Time catalog loading separately from downloads. |
| [TaskWiz](https://github.com/BatchRouter/TaskWiz/releases/tag/v0.1.0) 0.1.0 | twz | 4 | Use demo processes for automation. On a disposable host measure sample interval, CPU overhead and process identity checks. |
| [WatchWiz](https://github.com/BatchRouter/WatchWiz/releases/tag/v0.2.0) 0.2.0 | wwz | 4 | Compare event latency and losses against polling for controlled create, rename and delete bursts. |
| [ZipWiz](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.7) 0.3.7 | zwz | 6 | Verify round trips, macOS helper discovery, extraction boundaries and archive size. Compare time and size separately with 7-Zip. |

The [three CLI comparisons](benchmarks.md) include raw timing and memory data for GrepWiz, HashWiz and CopyWiz. Only GrepWiz led on median elapsed time in this first run. A second host and a wider range of inputs are needed before extending that claim.

## Historical installers

Every public tag in the 21 December snapshot has a [local package](candidates.md). Of 136 files, 133 are unsigned candidates and three are the publisher's existing StartWiz setup files. The [publication ledger](published.md) still shows 133 gaps, including 84 immutable releases. Keep the historical files separate from the original tags.

ExeWiz 0.5.1 verified 375 native target trees and 23 web entries across [117 archive builds](history-SHA256SUMS). All 98 Linux-compatible archives installed and uninstalled in temporary profiles. The managed bytes matched the original IDs, versions and SHA-256 values. The foreground runner returned command help for 75 versions. In a private X11 session, GrepWiz 0.1.0 displayed help and returned its version from an interactive terminal. StartWiz 0.2.0 opened the historical picker with no products selected. The other 19 releases in this group are Windows-only previews.

Chromium opened all 23 web entries offline. The checks followed a documentation link, opened the source listing, loaded the gallery and followed each archived StartWiz home link. A scan of 153 HTML files found no missing local links or assets. The three existing StartWiz setup attachments passed extraction on all six targets. The test did not execute those bootstraps.

A separate rebuild of CoreWiz 0.3.0, GrepWiz 0.1.0 and ShellWiz 0.1.0 matched the first packages byte for byte. Remaining checks include native desktop launch on each host, first-run trust prompts, update behavior and distribution signing.

## Six native hosts

These counts come from two separate jobs per host. The installer numbers link to the lifecycle logs. The native Tally numbers link to the source build logs, which also cover PNGInfo. The same [16 unsigned installer files](candidate-SHA256SUMS) passed on each of their declared targets. The test checked the installed copy, removal and the unchanged original. The three Windows desktop previews have no CLI test. StartWiz has a separate builder.

| Host | Install and remove | CLI help | Native Tally | Runtime Tally | PNGInfo |
| --- | ---: | ---: | ---: | ---: | --- |
| windows-x64 | [16](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854895925) | 13 | [6](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856922045) | 2 | Pass |
| windows-arm64 | [4](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854895883) | 4 | [5](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856922236) | 2 | Pass |
| macos-x64 | [13](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854896094) | 13 | [5](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856921617) | 2 | Pass |
| macos-arm64 | [13](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854896177) | 13 | [6](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856922259) | 2 | Pass |
| linux-x64 | [13](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854895911) | 13 | [6](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856922055) | 2 | Pass |
| linux-arm64 | [4](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133/job/156854896029) | 4 | [6](https://github.com/BatchRouter/ExeWiz/actions/runs/50824940453/job/156856921993) | 2 | Pass |
| Total | 63 | 60 | 34 | 12 | 6 |

The [PNGInfo experiment](https://github.com/BatchRouter/ExeWiz/tree/1a766ed/research/native/pnginfo) compared the same 1,350-byte source package with a direct Go build on each host. Each program read a real PNG and counted nonopaque pixels. Both builds also rejected three invalid inputs. The developer command requires a reviewed digest and an installed compiler. Linux x64 also passed a [fresh offline build](packaging.md#test-a-source-build-without-network-access). None of these hosted jobs establishes double-click behavior, speaker output or physical GPU performance.

## Native CoreWiz example

The [mount field inspector](mount-inspector.md) exercises the two libraries in a native window and a terminal. On Linux x64 with Rust 1.100.1, the release build passed its fixture test and Clippy. The two source crates passed their original tests and package verification separately.

A temporary install recipe used `com.batchrouter.corewiz.mounts`, version `0.1.0`, mode `install` and one `linux-x64` target. The target contained the release binary as both `corewiz-mounts` and `ewz-cli`, plus the license. Two unsigned builds with the [development runner](https://github.com/BatchRouter/ExeWiz/tree/8d2514a) produced SHA-256 `1eb5838179d296f50fb9979081bff57b66fd9f27c33d3f7073e896384033c712`. These local test files are separate from the public crate downloads.

The direct program and `ewiz exec --yes CoreWiz-Mounts.ewz -- --inspect` with the same arguments agreed on a CIFS path with an escaped space, an invalid UTF-8 byte and a Unicode share. Both returned 2 and printed usage to standard error on an unknown option. On a private Xvfb display, `ewiz run --yes CoreWiz-Mounts.ewz` opened a window. Changing the filesystem to ext4 cleared the network match. Reset restored the original screenshot byte for byte. The window resized to 375 × 300 and closed with Escape.

## Catalog and agent checks

StartWiz v0.2.14 still offers the older catalog. Its successor at [22c09c4](https://github.com/BatchRouter/StartWiz/commit/22c09c4) passed checks for 133 asset names and checksum entries across 18 projects. The terminal catalog covers 15 installable products. The site also lists other downloads. The local StartWiz EWZ repack uses the released v0.2.14 desktop and terminal binaries, so the refreshed catalog needs a new build.


The [McpWiz candidate](https://github.com/BatchRouter/McpWiz/pull/25) passed native and bundle installation checks. A local stdio client using [83993db](https://github.com/BatchRouter/McpWiz/tree/83993db) found 15 read-only tools and all 13 compatible command backends. It checked the 20 README digests against Python, searched the conformance sources, planned a ZipWiz installation and rejected an outside path. The default profile cannot modify files, inspect live processes, open Windows desktops or contact arbitrary APIs. A separate disposable test enabled TaskWiz with simulated data. An independent Python client also exercised writes on generated data, archive round trips, missing commands and an HTTP allowlist against a local endpoint. CoreWiz, DesignWiz and DocWiz supply guidance and resources.

Codex CLI 0.172.0 also discovered the development server in a [fresh local app server](https://github.com/BatchRouter/McpWiz/blob/83993db/tests/e2e/codex_discovery.py). Its McpWiz catalog contained all 15 read-only tools with object input schemas. No optional tools appeared. Discovery and the separate stdio calls used the same registered command. The new client started without a chat or model call.

The [integration test](https://github.com/BatchRouter/McpWiz/blob/83993db/tests/e2e/stdio_release_smoke.py) checked 13 public Linux x64 releases with the MCP Python SDK 2.3.0. All 20 project guides matched the registered server's catalog. The guide distinguishes missing executables from operations hidden by permissions. ApiWiz needs approved URLs, TaskWiz requires process access and three desktop launchers need Windows and desktop permission. `exewiz_test` extracts all targets in temporary storage without launching the app. A successful extraction leaves runtime behavior untested.

The [ExeWiz source experiment](https://github.com/BatchRouter/ExeWiz/pull/17) is independent of the installer candidates. They use the existing native payload format. A source-only Tally package contains a manifest, source and SDK helper. Current samples require development tools and are restricted to reviewed fixtures. In the [expanded six-host run](https://github.com/BatchRouter/ExeWiz/actions/runs/50821905730), all 48 input digests matched. C, C++, Go, Rust and C# compiled natively on each host. Java compiled natively on four. Python and JavaScript ran under their runtimes. The [follow-up window results](https://github.com/BatchRouter/ExeWiz/blob/8d2514a/research/results/8a0c58f.json) include software rendering measurements for all six hosts.

The [independent four-language study](https://github.com/BatchRouter/ExeWiz/tree/8d2514a/research/native/sum) accepts reviewed source beyond the built-in Tally fixtures. Linux and Windows on both CPU families passed all four programs. C and Go matched direct build hashes on those four hosts. Rust and C++ matched on Linux and differed on Windows. The source runner requires an explicit digest and a trusted local compiler. It does not sandbox compilation.

README changes are tracked in [BenchWiz #19](https://github.com/BatchRouter/BenchWiz/pull/19), [DesignWiz #28](https://github.com/BatchRouter/DesignWiz/pull/28), [FileWiz #21](https://github.com/BatchRouter/FileWiz/pull/21), [KeyWiz #21](https://github.com/BatchRouter/KeyWiz/pull/21), [ShellWiz #41](https://github.com/BatchRouter/ShellWiz/pull/41), [StartWiz #81](https://github.com/BatchRouter/StartWiz/pull/81), [TaskWiz #5](https://github.com/BatchRouter/TaskWiz/pull/5) and the ExeWiz PR above. Verify the default branches again after review.

## Release workflow checks

The first twelve draft changes cover [ApiWiz](https://github.com/BatchRouter/ApiWiz/pull/29), [BenchWiz](https://github.com/BatchRouter/BenchWiz/pull/19), [CopyWiz](https://github.com/BatchRouter/CopyWiz/pull/38), [DiskWiz](https://github.com/BatchRouter/DiskWiz/pull/28), [GrepWiz](https://github.com/BatchRouter/GrepWiz/pull/19), [HashWiz](https://github.com/BatchRouter/HashWiz/pull/20), [McpWiz](https://github.com/BatchRouter/McpWiz/pull/25), [SearchWiz](https://github.com/BatchRouter/SearchWiz/pull/41), [SpaceWiz](https://github.com/BatchRouter/SpaceWiz/pull/37), [TaskWiz](https://github.com/BatchRouter/TaskWiz/pull/5), [WatchWiz](https://github.com/BatchRouter/WatchWiz/pull/19), [ZipWiz](https://github.com/BatchRouter/ZipWiz/pull/65). Each assembles EWZ after the native archives pass validation. The tag job checks the checksum manifest against the digest from the build job before publishing. [GrepWiz](https://github.com/BatchRouter/GrepWiz/actions/runs/50844025374) passed its four platform builds and packaging job. Check each remaining run independently.

The local replay used the original downloads for all 16 pinned native applications and reproduced each existing candidate. The same comparison passed for the latest CoreWiz, DesignWiz and DocWiz offline packages. For FileWiz and KeyWiz, a second replay rebuilt portable archives from the original Windows binaries and checked the license text against the published ZIP. All three Windows archives passed the file and architecture checks. A local replay cannot demonstrate user interaction on Windows.

The CoreWiz tag workflow now stages the two verified crates and the offline viewer in one release. The [DocWiz site](https://github.com/BatchRouter/DocWiz/actions/runs/50846834653) and [DesignWiz gallery](https://github.com/BatchRouter/DesignWiz/actions/runs/50846846466) passed their hosted packaging checks. The Windows preview changes are in [FileWiz](https://github.com/BatchRouter/FileWiz/pull/21), [KeyWiz](https://github.com/BatchRouter/KeyWiz/pull/21) and [ShellWiz](https://github.com/BatchRouter/ShellWiz/pull/41). The transfer tests for all six projects rejected a missing installer, an extra download and a changed manifest digest. StartWiz owns its bootstrap. The [ExeWiz workflow](https://github.com/BatchRouter/ExeWiz/blob/8d2514a/.github/workflows/release.yml) retains the standalone kits and platform installers alongside its EWZ. No candidate here changes the [public ledger](published.md).
