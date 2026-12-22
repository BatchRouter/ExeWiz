# What 136 releases tell us about EWZ compatibility

21 December 2026 · [Per-release measurements](../results/installer-matrix.tsv) · [Native compiler experiments](../results/README.md)

A single EWZ can deliver the builds a publisher already provides. It cannot supply a missing OS build. Across 20 Wiz projects, 22 archived or current native releases supplied only Windows x64 builds. Installing an EWZ that contains native executables also says nothing about whether a compiler can build the application from source on a new machine.

## What we measured

The [GitHub release snapshot](https://github.com/BatchRouter/CoreWiz/blob/63d93a562f319f53b9adf9671e77a3d4fd9b09b8/docs/ewz-coverage.md) contained 136 public tags including 25 previews. Only three had a matching setup attachment. We preserved those files and built 133 unsigned candidates from published assets. GitHub marked 84 of the 133 tags immutable. A future archive needs to map each file to its exact original tag and digest without changing release history.

| Package group | Files | Extracted target trees | Linux x64 check |
| --- | ---: | ---: | --- |
| Current native builds | 16 | 63 | 13 commands returned help. Three Windows previews had no Linux build. |
| Earlier native builds | 94 | 375 | 75 commands returned help. Nineteen Windows previews had no Linux build. |
| Offline resources and catalogs | 23 | 23 | All 23 opened offline in Chromium. |
| Published StartWiz bootstraps | 3 | 18 | All three passed extraction checks. This first pass stopped at extraction. See the separate desktop check below. |
| Total | 136 | 479 | 111 managed install and removal checks on Linux x64 |

The [matrix](../results/installer-matrix.tsv) gives each file's exact SHA-256, byte length, release channel, extracted targets and Linux test. A web target counts once. A bootstrap for six targets counts six times. The numbers count repeated versions and shared components. They do not measure unique applications or compiler support.

## Finding a specific installer

The [collection index](../results/versioned-installers.tsv) gives every package a distinct filename, such as `SearchWiz-v0.1.0-Setup.ewz`. Use the product and release to join it to the [598 input records](../results/installer-inputs.tsv). We checked each asset name, size and SHA-256 against its GitHub release. The two tables cover 136 releases, including 25 previews. GitHub marked 87 releases immutable, including 84 without a published setup, on 21 December 2026.

All 136 file digests, byte counts and target lists matched the earlier extraction matrix. Together the EWZ files occupy 4,374,938,215 bytes. The archive includes the tables and [build instructions](../suite/packaging.md). The full binary collection stays outside Git.

| Index kind | Files | What happens when opened |
| --- | ---: | --- |
| App | 110 | Installs a native application for a listed target. |
| Pages | 23 | Opens an offline resource or catalog. |
| Setup | 3 | Opens the original StartWiz picker. The picker can fetch a different release. |

Only the three Setup rows correspond to public EWZ downloads. The remaining 133 are review builds. A source link points to the upstream release. A matching digest establishes which bytes we checked. It cannot establish publisher approval or a successful desktop launch.

To rebuild, check out [CoreWiz b9b13f2](https://github.com/BatchRouter/CoreWiz/tree/b9b13f230340112d6d13930b71ea4bb2deb8dd27) with its original directory structure and follow the [packaging guide](../suite/packaging.md). The [collection builder](../suite/collection.py) and [workflow](../suite/ewz-collection.yml) are included for inspection. The [hosted sample](https://github.com/BatchRouter/CoreWiz/actions/runs/50881731885) rebuilt six packages from 19 assets for 20 targets. We downloaded the result and compared all six EWZ files and both tables with a separate Linux build. Every byte matched. The sample covered CoreWiz, FileWiz, GrepWiz, SearchWiz, StartWiz and ZipWiz.

With [McpWiz 4cfdd6a](https://github.com/BatchRouter/McpWiz/blob/4cfdd6afb884fb7e631572cf1b9cc4a56e0cad57/docs/tools.md#look-up-an-ewz-installer), call `wiz_guide` with `{"project":"SearchWiz","include_installers":true}`. Match the release and target, then check the file against the returned digest. The guide reads a fixed snapshot. It cannot tell whether the file is installed or whether a newer version exists.

The [catalog audit](../../scripts/check_mcp_catalog.py) matched all 136 records on the registered Linux server. The default 20 guides and 15 read-only tools produced the same catalog as before. We then used isolated read-only sessions to look up all 136 files by release and run `exewiz_inspect` and `exewiz_test` with the development runner at `d7a9096`. Every version and digest matched. The 479 target records matched the [earlier extraction results](../results/mcp-installers.tsv) byte for byte. No payload ran. The released ExeWiz 0.5.1 CLI also verified all 136 packages independently. SearchWiz v0.1.0 still identifies itself as `com.batchrouter.findwiz`, so code that derives the application ID from the filename would reject a valid file.

### McpWiz 0.4.0 candidate

The [six-platform build](https://github.com/BatchRouter/McpWiz/actions/runs/50890275668) for [McpWiz 851f0b0](https://github.com/BatchRouter/McpWiz/tree/851f0b02ce605f558761ff600e688f15ac527253) produced six native downloads and an MCP bundle. After checking their seven artifact digests, we assembled a 124,035,740-byte installer with SHA-256 `373316d0c0114b1bcc21a160331a19083c1b0d136551c0a98213900d265f123f`. All nine non-manifest assets matched the generated checksums. ExeWiz verified all six target trees and launched the Linux x64 CLI, which returned `mwz 0.4.0`. These are candidate checks, separate from the published 0.3.0 release.

On Linux, Codex discovered 15 read-only tools. The server reported 13 available backends and 20 projects. Its catalog and the 479 extracted target records matched the earlier files byte for byte. The check did not run the applications in those 136 packages.

## Testing a package through an agent

The [read-only Linux catalog](../results/mcp-catalog-linux.json) comes from [McpWiz 83993db](https://github.com/BatchRouter/McpWiz/tree/83993db). A fresh Codex app server discovered 15 tools. The independent [catalog check](../../scripts/check_mcp_catalog.py) matched all 20 project guides to the same server's tool list. It found 13 installed backends. ApiWiz and TaskWiz need separate permissions. FileWiz, KeyWiz and ShellWiz also require Windows. CoreWiz, DesignWiz and DocWiz have guides and resources.

The [McpWiz package workflow](https://github.com/BatchRouter/McpWiz/actions/runs/50864013547) passed all six native builds and six bundle installation checks. Publication was skipped. On Linux x64 the registered build and ExeWiz 0.5.1 verified [479 target trees](../results/mcp-installers.tsv) across all 136 pinned files. The MCP client confirmed that the launcher reported no execution. Of the 136 files, 133 were local installer candidates. Only the three StartWiz attachments came from published EWZ downloads.

Use `exewiz_inspect` for metadata and integrity. Use `exewiz_test` when you also need a per-target staging report. The [replay](../../scripts/check_mcp_installers.py) copies one package into each worker's empty workspace, verifies the pinned SHA-256, compares the results from both calls, and checks that no workspace file changed. It rejects missing targets, inconsistent MCP text and structured results, exposed update channels and any report of execution. A successful result does not verify how the app runs on the target OS.

Use Python 3.12 with `mcp==2.3.0`. The catalog command requires a trusted local Codex registration. The second command starts its own read-only servers. Supply the directory of current setup candidates and the archive organized by project and release. Large packages can exceed the server's default 60-second timeout under load. This replay allows 300 seconds per backend call.

```sh
python3 scripts/check_mcp_catalog.py > local-catalog.json
python3 scripts/check_mcp_installers.py /path/to/mwz /path/to/ewiz current history --jobs 2 > targets.tsv
# For a versioned collection and a server that supports installer lookup, use this instead.
python3 scripts/check_mcp_installers.py /path/to/mwz /path/to/ewiz --collection review --jobs 2 > targets.tsv
cmp targets.tsv research/results/mcp-installers.tsv
```

## Verification time by target count

The same MCP replay with the optimized runner at `6c75a21` produced a byte-for-byte match for the [479 target records](../results/mcp-installers.tsv) from 0.5.1. Both runs used McpWiz `83993db` and the same 136 input digests. This checks extraction and reporting. It does not show that a target launched or that a public release includes the file.

The first implementation verified the entire archive again for each target during staging. [6c75a21](https://github.com/BatchRouter/ExeWiz/commit/6c75a21) keeps the initial inspection and stages every target in a single second pass. It compares each staged tree against the verified manifest and removes the tree before extracting the next. Reopening the file at the end catches replacement of the original path.

| Package | Targets | Previous median | New median | Previous CPU time | New CPU time |
| --- | ---: | ---: | ---: | ---: | ---: |
| FileWiz 0.1.0 | 1 | 968 ms | 941 ms | 841 ms | 853 ms |
| BenchWiz 0.1.0 | 4 | 3,475 ms | 1,500 ms | 3,198 ms | 1,430 ms |
| StartWiz 0.2.0 | 6 | 3,884 ms | 1,188 ms | 3,719 ms | 1,155 ms |

The [raw observations](../results/target-checks-linux.json) compare optimized Linux x64 builds at e415a53 and 6c75a21. The [driver](../../scripts/compare_target_checks.py) ran one warmup and six timed trials per build and package, alternating order and requiring byte-identical JSON and empty stderr. Wall time includes startup. CPU time is the median of user and system time combined. Other installer checks were running on the same host. The larger gains on the four- and six-target fixtures warrant further tests. The one-target case showed little change and slightly higher CPU time. These measurements cover three packages and say nothing about launch speed or competing installers.

```sh
python3 scripts/compare_target_checks.py /path/to/previous/ewiz /path/to/new/ewiz history > timings.json
```

## Reproduction and limits

1. Use the [pinned builder and instructions](https://github.com/BatchRouter/CoreWiz/tree/63d93a562f319f53b9adf9671e77a3d4fd9b09b8/scripts/ewz). Check the release digest and publisher checksum before extracting. Use ExeWiz 0.5.1 to package each release and verify every target. Compare the output with the matrix. CoreWiz 0.3.0, GrepWiz 0.1.0 and ShellWiz 0.1.0 each reproduced byte for byte in a second local build.
2. Use a disposable user profile for each trusted package. Compare the registered name, version and ID, then compare the managed copy with the original bytes. Use the foreground runner to request help or check the web entry. Remove the app and confirm the input file still matches. Published bootstraps get only an extraction check with `ewiz test FILE --json`.
3. Separately test a visible desktop. On Linux x64 a private X11 display showed the GrepWiz 0.1.0 command prompt and its version output. StartWiz 0.2.0 opened the historical picker with no products selected. The web checks exercised documentation navigation, source disclosure, the gallery and the StartWiz home link. A static scan covered 153 HTML files. External download links still require a network.
4. For earlier SearchWiz releases, expect the original FindWiz identity. For ShellWiz, explicitly request preview mode. For CoreWiz, preserve the original crates beside the source viewer. These exceptions matter when testing an upgrade or selecting the correct entry point.

The [six-host installation run](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133) covers the 16 current native packages. The historical Linux results cannot qualify the remaining Windows and Mac desktops. Before public distribution, test signing, OS prompts, upgrade and rollback, then verify the uploaded bytes anonymously. An archive digest alone does not authenticate a publisher.

## Repeat checks and a native desktop example

A [second installer run](https://github.com/BatchRouter/CoreWiz/actions/runs/50847554461) passed the same 63 install and removal paths across all six hosts. The 60 packages with command entries returned help. On 21 December, a new query of public releases reproduced the tag, channel, immutability and EWZ asset list in the [release ledger](https://github.com/BatchRouter/CoreWiz/blob/b9bb147/docs/ewz-coverage.md). All 14 installed Linux commands reported their latest release versions. CoreWiz, DesignWiz and DocWiz supplied local resources. FileWiz, KeyWiz and ShellWiz had Windows-only builds.

The [CoreWiz mount inspector](https://github.com/BatchRouter/CoreWiz/tree/b9bb147/examples/desktop) is a separate native example for the two libraries. The [command checks](https://github.com/BatchRouter/CoreWiz/actions/runs/50853163067) ran on Windows x64, Linux x64 and both Mac architectures. A local Linux x64 EWZ exposed that same binary through a desktop entry and an adjacent `ewz-cli`. Terminal execution through the EWZ matched direct command results for escaped paths, Unicode, invalid UTF-8 bytes and invalid arguments. In the [desktop test](https://github.com/BatchRouter/CoreWiz/blob/b9bb147/docs/wiz-audit.md#native-corewiz-example), resetting a changed field restored the original screenshot. The example uses a prebuilt executable and stays outside the 136-tag history.

## Testing the launcher as its own application

The ExeWiz 0.5.1 kits contain four demo packages. The [new Linux x64 kit](https://github.com/BatchRouter/ExeWiz/actions/runs/50842096401) ships without them. Removing those four files unconditionally broke packaging for the smaller kit. The builder now removes a known demo only when present. The format still rejects unexpected nested packages.

A local replay used all 18 published files for 0.5.1. The six old kits reproduced the installer digest in the matrix. A separate compatibility check replaced only the Linux x64 input with the new kit. All six targets passed extraction. That deliberately mixed set was a test fixture. It cannot qualify a release.

Keep the six kit artifacts separate until their checksums and copies of the manual agree. A flat download can silently replace one host's manual or checksum list with another's. The [release workflow](../../.github/workflows/release.yml) builds all inputs at one revision. It keeps standalone platform installers available for machines without an EWZ handler.

## Linux desktop shortcuts

The Debian package registered the right handler, but ExeWiz originally searched only the current user's data folder when creating a menu entry. GrepWiz installed without a shortcut. After the fix, ExeWiz found the system launcher at `/usr/lib/exewiz/ExeWiz` and created the menu entry without another registration step.

On 21 December 2026, 14 Linux x64 candidates and one published StartWiz package passed [30 launches](../results/linux-menu.tsv). Both StartWiz packages reported version 0.2.14. Their digests differ. The published file matches the release matrix. We opened setup and closed it without selecting or installing products. The original matrix records the earlier extraction checks.

1. Build the two release binaries and run `bash packaging/linux/package.sh 0.5.1 x64 target/release dist`. Use a trusted build on x64 Linux with Bubblewrap, the X11 and D-Bus utilities, Xvfb, xauth, xdotool, shared-mime-info, desktop-file-utils, Mesa software rendering, Python 3.11 or later, Pillow and python3-xlib.
2. Run `bash scripts/menu_sandbox.sh dist/ExeWiz-0.5.1-linux-x64.deb /path/to/GrepWiz-Setup.ewz` with a [pinned candidate](../suite/candidates.md). Repeat for each file. The [wrapper](../../scripts/menu_sandbox.sh) extracts the Debian package into a private root, rebuilds the MIME cache and starts a fresh display, home, process namespace and offline network namespace. The host package database stays untouched.
3. The [window test](../../scripts/check_menu_linux.py) checks the source digest, validates the desktop file and compares the managed copy with its input. It runs `gio launch` on the menu entry and `gio open` on the installed `.ewiz` file. Each time it checks the window title, executable path, size and color count, requests a normal close and waits for the process to exit. Removal must clear the managed file and shortcut. The color columns count distinct colors in 160 × 120 samples. A blank window fails below 16 colors.
4. The [installed handler test](../../scripts/check_installed_menu.py) separately creates a signed fixture, checks cancellation and reinstall, then rejects a different signing key and a truncated update. A valid update must preserve consent and survive an attempted downgrade. Removal and reinstall must leave the portable copy unchanged. This sequence passed locally on Linux x64 and in the [six-host run at 08bb20b](https://github.com/BatchRouter/ExeWiz/actions/runs/50858603503). The [native installer workflow](../../.github/workflows/installers.yml) inspected the actual Windows Start menu target and arguments, macOS Applications symlink and Linux desktop command on x64 and ARM64. The Windows and macOS checks inspected links without launching graphical payloads. The Linux jobs installed the Debian package and listed the RPM contents.

The launch test exercises desktop dispatch after approval. It does not cover trust prompts, physical hardware or every application feature. DiskWiz reported no drives because the private root excluded host devices. Windows-only previews and projects distributed as resources remain outside these 14 results. All 15 tested packages use prebuilt programs.

### A passing launch can still hide a control

We repeated both launch paths with a Debian package built at [7cd31c7](https://github.com/BatchRouter/ExeWiz/tree/7cd31c76be71b29534d4ec517a09df3c7247fe17). All 14 candidates matched the [earlier rows](../results/linux-menu.tsv) by package digest, program version, executable and window size. Each closed and uninstalled. TaskWiz showed different color counts on both launches. The test only uses color count to detect nearly blank windows.

Visual review caught an overlap that these checks missed. At the default 740-pixel width, **Open package** covered part of **Library**. At 640 pixels it also obscured **Doctor**. The development launcher now measures the space left for actions and hides labels as the window narrows. The shared buttons preserve tooltips and accessible names. We inspected nine widths from 490 to 980 pixels under Xvfb and clicked Library and Settings at 490, 640, 740 and 980. Both opened the requested page at each width. A regression test compares the selected Library and Open button bounds at eleven widths. Existing public binaries still have the original layout.

## First launch and reopen

The [CoreWiz window test](https://github.com/BatchRouter/CoreWiz/tree/1fe26340cc4ac9ee4af81ebaf8bfbc65dedd06c8/scripts/ewz) runs each installed package twice with `ewiz run`. The probe accepts only a visible window at least 200 × 120 belonging to an executable in that installation's private runtime folder. It checks visibility again after a second, requests a normal close and waits for exit before reopening. The [collector](../../scripts/collect_desktop_launches.py) checks identities against the [release matrix](../results/installer-matrix.tsv), pairs both launches with the matching removal result, and rejects incomplete host logs.

On a [private Linux x64 display](../results/reopen-local.tsv), all 13 compatible app candidates and the separately published StartWiz 0.2.14 setup passed both launches and removal. ExeWiz `bcbe5ab` ran in a separate Bubblewrap environment per candidate with no host network, home directory or running desktop. These checks complement the menu and file association tests above. A correctly sized window still needs checks for visual content, keyboard navigation, preferences, permissions and device access.

The [hosted run](https://github.com/BatchRouter/CoreWiz/actions/runs/50872440453) used the same checks on six machines. The jobs used different sets of apps because some releases lack ARM64 binaries and three previews only support Windows x64. These are counts of app and host combinations. The local repeat above is excluded.

| Original package on host | Confirmed pairs with removal | What the probe observed |
| --- | ---: | --- |
| [Linux x64](../results/reopen-linux-x64.tsv) | 14 / 14 | Two windows per app on a virtual display |
| [Linux ARM64](../results/reopen-linux-arm64.tsv) | 5 / 5 | Two windows per app on a virtual display |
| [macOS on Apple silicon](../results/reopen-macos-arm64.tsv) | 14 / 14 | Two windows per app |
| [macOS on Intel](../results/reopen-macos-x64.tsv) | 14 / 14 | Two windows per app |
| [Windows ARM64](https://github.com/BatchRouter/CoreWiz/actions/runs/50872440453/job/157024498069) | 0 / 5 | No qualifying window before the 40-second deadline |
| [Windows x64](https://github.com/BatchRouter/CoreWiz/actions/runs/50872440453/job/157024498096) | 0 / 17 | 14 timeouts and three pairs of small windows |

The [Windows record](../results/windows-first.tsv) includes the package and executable hashes for each target. FileWiz, KeyWiz and ShellWiz showed windows 149 pixels tall on both attempts and uninstalled. All three applications can display an error dialog. The first probe accepted them because they cleared its 120-pixel threshold. We cannot confirm that any of the three reached its main view. The [updated probe](../suite/desktop.ps1) checks the window class, a minimum height of 240 pixels and the process exit code. The other 19 cases reached the first launch but produced no matching window. A timeout alone cannot identify the cause.

### What changed with a software renderer

We kept the original EWZ files for the install and command checks. The [test builder](../suite/software_graphics.py) verified each archive and copied its target into a temporary single-platform project alongside a pinned [Mesa llvmpipe](https://docs.mesa3d.org/drivers/llvmpipe.html) DLL. This software renderer runs on the CPU. Packaging a second EWZ also changed the manifest and archive layout. The [hosted trial](https://github.com/BatchRouter/CoreWiz/actions/runs/50875779894) used a fresh worker, so these results cannot by themselves establish which change fixed startup.

| Windows host | Verified first and repeat window with removal | Evidence |
| --- | ---: | --- |
| [ARM64](https://github.com/BatchRouter/CoreWiz/actions/runs/50875779894/job/157036692374) | 5 / 5 | [Executable, renderer and archive checksums with dimensions](../results/mesa-windows-arm64.tsv) |
| [x64](https://github.com/BatchRouter/CoreWiz/actions/runs/50875779894/job/157036692409) | 15 / 17 | [Incomplete run with both failures retained](../results/windows-mesa-partial.tsv) |

DiskWiz opened twice and reported removal, then Windows refused to delete its temporary directory. SearchWiz did not exit on close and left the loaded renderer locked. The [SearchWiz source](https://github.com/BatchRouter/SearchWiz/blob/0a7354710f249741814eee0a01625765e93e8f92/src/bin/searchwiz/tray.rs#L614-L628) confirms that closing its main window can leave the program running in the tray. The x64 job failed. The table preserves its 15 completed pairs separately from the two failures. Blank cells mean the probe did not emit a complete pair. The [revised Windows test](../suite/desktop.ps1) checks the SearchWiz executable and owner before invoking its Quit command. The [installer test](../suite/check_install.py) now waits for temporary directory cleanup before printing success. The next run tested both changes.

### Repeat with the revised Windows probe

All 17 [Windows x64 cases](https://github.com/BatchRouter/CoreWiz/actions/runs/50881732100/job/157077941498) passed. The [x64 records](../results/mesa-windows-x64.tsv) include two 916 × 659 windows for SearchWiz and two 1040 × 807 windows for DiskWiz. Both completed cleanup. The five [Windows ARM64 cases](https://github.com/BatchRouter/CoreWiz/actions/runs/50881732100/job/157077941635) reproduced the [earlier measurements](../results/mesa-windows-arm64.tsv) byte for byte.

These 22 pairs used CPU rendering with a private copy of Mesa. The probe checked the window class, dimensions, process exit and cleanup. It did not check each window's contents or test the original packages on a physical GPU.

The [collector](../../scripts/collect_desktop_launches.py) requires a passing original installation and removal, a new archive digest, the original entry name and executable digest, and the renderer checksum from the CoreWiz snapshot. It also checks both window sizes against the stricter Windows minimum. Only the first Mesa trial predates the new window class and exit code checks. Keep its results separate from the [original installer outcomes](../results/windows-first.tsv). No renderer was installed system-wide.

To reproduce the ARM64 table, download the completed job log as text, then run this command from ExeWiz.

```sh
python3 scripts/collect_desktop_launches.py windows-arm64 windows-arm64.log --mesa
```

### How to choose a Windows graphics backend

A working command and a blank desktop can coexist even when the executable is identical. ExeWiz currently selects the Glow backend in [eframe 0.34.3](https://github.com/emilk/egui/blob/0.34.3/crates/eframe/src/epi.rs#L622-L647). Its [cube and sphere test](../../src/lab/suite/render.rs) uses OpenGL shader compilation and readback. A different UI backend would also need an equivalent shader test.

1. Repeat the original and a single-target repack without Mesa on the same host as the Mesa build. Log the actual adapter, graphics API and driver where available. Require a main window with known content, keyboard input, normal exit and a successful reopen.
2. Keep the temporary library in CI. The DLL alone measured 55,581,184 bytes on ARM64 and 58,330,112 on x64 before compression. Compare download size, cold startup, CPU and peak memory before considering distribution.
3. Prototype a Windows Direct3D path in one application. [Microsoft WARP](https://learn.microsoft.com/en-us/windows/win32/direct3darticles/directx-warp) is a software option for Direct3D. A Glow application cannot select it as an OpenGL driver. Verify which adapter the prototype actually selects on each architecture. Keep a working native error message if initialization fails.
4. Repeat on a physical GPU, a software-only Windows worker and a remote desktop. Keep frame times and image comparisons separate for each. Require an unmodified production installer to pass the supported configurations before closing the Windows task.

## Public download links

The [DocWiz candidate](https://github.com/BatchRouter/DocWiz/tree/ee5aba5626b82a8c4e8b7907c6e39f99e6e49ac8) contains 22 HTML pages. On 21 December 2026, anonymous HTTPS HEAD requests following redirects returned HTTP 200 for [138 distinct release asset links](../results/doc-links.tsv). The only linked EWZ is the published StartWiz 0.2.14 picker. TaskWiz uses direct downloads because the picker lacks it. These responses establish availability at the time of the check. They establish neither integrity nor installability.

The local DocWiz 0.2.2 candidate had SHA-256 `163ba028aebf918ac976c23e79229ac74cf7b24fa8f3ce81ebd1e455d17ed12b`. Both release checksums matched. Offline search, download links and page widths passed on the extracted site at 390 and 1280 pixels. This build remains separate from the published release ledger.

## Implications for the source format

Keep independent results for package integrity, compiler output and runtime behavior. Record the intended target and the actual host architecture, then check the resulting executable and native dependencies. A package that launches through a browser, interpreter or embedded executable must keep that classification even when its visual tests pass. Use the [source-only conformance suite](../../sdk/conformance/README.md) to compare compiler profiles separately.
