# Build an offline installer

Use Python 3.11 or later and a verified ExeWiz 0.5.1 kit. The script runs from ExeWiz and reads [the pinned inputs](releases.json). Each product retains its upstream version, resources and notices. The setup files carry existing native binaries. The separate [source-only research](https://github.com/BatchRouter/ExeWiz/pull/17) uses a different experiment.

```sh
python3 scripts/ewz/package_apps.py --ewiz /path/to/ewiz --output dist TaskWiz
ewiz inspect dist/TaskWiz-Setup.ewz
ewiz test dist/TaskWiz-Setup.ewz --json
```

Omit the product names to build all 16 pinned products. Supply `--cache /path/to/archives` to read verified archives from `PRODUCT/vVERSION/FILENAME` offline. The packer checks size and digest before extraction, restricts paths, materializes local aliases, preserves existing app bundles and creates a minimal bundle for flat Mac archives. ShellWiz opens in preview mode. ExeWiz excludes four nested demo packages from its launcher kit. Use a standalone ExeWiz kit for first installation.

Each desktop entry launches with no arguments. Where an upstream CLI exists, a copy appears beside the desktop entry as `ewz-cli` or `ewz-cli.exe`. The [new terminal runner](https://github.com/BatchRouter/ExeWiz/pull/17) uses that path. Try `ewiz TaskWiz-Setup.ewz -- list --demo --json` with that build. The current public 0.5.1 runner supports `ewiz install` and desktop launch. An installation requires explicit approval. Use disposable profiles in tests.

StartWiz owns its [setup builder](https://github.com/BatchRouter/StartWiz/pull/81) and bundles the matching terminal picker from its release staging folder. The three non-application projects retain their crate, npm, gallery and manual distributions. See the [product audit](https://github.com/BatchRouter/CoreWiz/blob/dev/docs/wiz-audit.md).

## Before publication

Refresh the pins using the upstream tag, byte length, release digest and published checksum list. Review any disagreement. Validate each target with the actual runner, including signed app bundles, packaged helper discovery, standard streams, launch consent, upgrade and removal. Rebuild the checksum manifest from final bytes. A successful extraction test cannot qualify a desktop for publication. Never replace an existing release file with a different build under the same name.

## Repeat the installation check

The [six-host workflow](../../.github/workflows/ewz-check.yml) builds 16 packages once and fetches the published StartWiz 0.2.14 setup separately. Each native runner receives the same bytes. The [21 December checksums](candidate-SHA256SUMS) identify the local and [hosted packages](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133) independently. Regenerate the list after changing pins or the packager. These are unsigned candidates and the checksum list alone cannot establish publisher identity.

For a trusted local build, put the checksum list in the package folder as `SHA256SUMS`. Run `python3 scripts/ewz/check_install.py /path/to/ewiz dist` with the ExeWiz foreground runner from revision `069b597` or later. Append product names to select a subset. The test verifies the input and installed bytes, the registered ID and version, CLI help where available, removal and the unchanged original. It uses a fresh profile for each app. Windows GUI previews get no CLI test. StartWiz has its own setup builder. The published StartWiz installer has a different application ID and its own pinned digest.

### Check the desktop entry twice

Use an isolated desktop or disposable VM with no personal data. These tests run native programs. The temporary profile isolates ExeWiz receipts but cannot isolate all application settings or devices. On Linux, use a private Xvfb server without a window manager, Python Xlib and a session bus. On macOS, use Swift with the macOS SDK. On Windows, use PowerShell 7.

```sh
python3 scripts/ewz/check_install.py /path/to/ewiz dist --desktop --startwiz dist/StartWiz-Setup.ewz
```

The [window probe](desktop.py) asks ExeWiz to run the installed copy without arguments or a second approval. It matches the owner of a visible window to a binary under that app's private runtime folder. A window must measure at least 200 × 120 and appear in observations at least a second apart. The probe requests a normal close, waits for the owner to exit and repeats the launch before removal. On [Windows](desktop.ps1) it rejects standard dialogs, unknown window classes, heights below 240 pixels and nonzero exit codes. The three Windows preview apps can show an error dialog when graphics initialization fails. On [macOS](desktop.swift) it checks a normal on-screen window and asks its application to quit.

SearchWiz 0.4.4 [hides its main window in the tray](https://github.com/BatchRouter/SearchWiz/blob/0a7354710f249741814eee0a01625765e93e8f92/src/bin/searchwiz/tray.rs#L614-L628) when its icon is available. If it stays open, the Windows probe verifies the hidden state, executable digest and ownership of the tray window before requesting [Quit SearchWiz](https://github.com/BatchRouter/SearchWiz/blob/0a7354710f249741814eee0a01625765e93e8f92/src/bin/searchwiz/tray.rs#L503-L507). It never force-stops a process. A changed binary or unrelated tray owner fails the check. The installer test retries Windows cleanup for up to five seconds and reports success only after deleting the private profile.

Each `WINDOW` record contains the input digest, platform, executable basename and dimensions for both launches. Check that the corresponding `PASS` line follows it. A passing window test leaves shell associations, pixel quality, keyboard access, functional workflows, upgrade behavior and physical devices for separate tests.

### Windows software rendering

On a Windows worker without a suitable OpenGL driver, replace `--desktop` with `--mesa PATH_TO_OPENGL32_DLL`. The [workflow](../../.github/workflows/ewz-check.yml) pins each [Mesa llvmpipe archive](https://github.com/mmozeiko/build-mesa/releases/tag/26.3.2). The [test builder](software_graphics.py) checks the extracted library, original EWZ and each target file against their SHA-256 values.

The original installer must pass installation, CLI help where available and removal. Then a separate disposable EWZ containing the same native files plus the renderer must open twice and uninstall. Only the second package produces `MESA_WINDOW` and `MESA_PASS`. Keep its results separate from tests of the original on physical Windows desktops. Never publish this temporary package or install its driver system-wide.

## Related checks elsewhere in ExeWiz

The [offline PNGInfo test](../../research/native/offline-png.sh) builds a [source experiment](../../research/native/pnginfo/README.md) without network access. The [native source workflow](../../.github/workflows/native-source.yml) runs the language suite with and without a window.

## Build a versioned installer collection

Use the [collection builder](collection.py) from an ExeWiz checkout on Linux x64 with Python 3.11 or later, curl, Go 1.27.0 and the ExeWiz 0.5.1 CLI. Start with one release. Replace `GrepWiz/v0.1.0` with `GrepWiz` for every reviewed version of that app or `all` for the whole collection. Use a new output directory each time.

```sh
python3 -B scripts/ewz/collection.py --ewiz /path/to/ewiz --output review GrepWiz/v0.1.0
python3 -B scripts/ewz/collection.py --ewiz /path/to/ewiz --output review --check GrepWiz/v0.1.0
(cd review && sha256sum --strict -c SHA256SUMS)
```

Open `review/index.html` to search by product or version and filter by operating system, CPU and channel. Keep the index beside its files. The [offline page](collection.html) requires no network for filtering or saving a package. Release links open GitHub. StartWiz setup downloads can change your system. Older versions can have known issues. Review the source and verify the checksum before running any package.

For offline builds, add `--cache DIR` to read original downloads from `DIR/PRODUCT/vVERSION/FILE`. Use `--source DIR` instead to import already built installers in that layout. The [ledger](../../docs/ewz-coverage.md) must match the pinned installer list. Add `--check-upstream` with an authenticated GitHub CLI to compare asset names, lengths, SHA-256 values, release channels and immutability with GitHub. For `all`, this also checks for new or missing projects and tags.

Each output name includes its original product and version. `installers.tsv` links the release, targets, byte length and installer digest. `inputs.tsv` records the original files, download URLs and publisher digests. `SHA256SUMS` covers the index, both tables and every EWZ. The builder checks package identity, version, mode and extracted targets with `ewiz test` before exposing the output folder. It never runs the packaged applications.

The [collection workflow](../../.github/workflows/ewz-collection.yml) builds six representative packages on pull requests. After integration, run it manually with a product name, an exact tag such as `SearchWiz/v0.1.0`, or `all`. Download the `Wiz-Installers` artifact within seven days and extract it before opening the index. This is a review artifact. Published coverage changes only after the actual release downloads have been checked.

On 21 December 2026 the full collection contained 136 installers totaling 4,374,938,215 bytes. All 479 target trees passed extraction. The 598 input records matched GitHub's published metadata. The index and its downloads passed offline browser tests at 320, 390 and 1280 pixels. These checks cover file identity and extraction. Desktop behavior and upgrade safety still require host tests.

## Rebuild historical installers

The dated [collection index](../../research/suite/candidates.md) maps each public tag to a package, channel and supported targets. The [release ledger](../../docs/ewz-coverage.md) tracks actual attachments separately. For the 117 archive entries, use a Linux x64 build host with Python 3.11+, Go 1.27.0, curl and the released ExeWiz 0.5.1 packager. Choose a new output directory.

```sh
python3 -B scripts/ewz/history.py --ewiz /path/to/ewiz --output archive \
  GrepWiz/v0.1.0 StartWiz/v0.2.0 ShellWiz/v0.1.0 DocWiz/v0.2.1
python3 -B scripts/ewz/check_history.py archive \
  GrepWiz/v0.1.0 StartWiz/v0.2.0 ShellWiz/v0.1.0 DocWiz/v0.2.1
```

Replace the list with `all` for the whole archive. Pass `--cache /path/to/archives` to the builder for offline inputs under `PRODUCT/vVERSION/FILENAME`. The [input list](history.tsv) pins names, lengths and SHA-256 values for 415 assets and 117 publisher checksum files. The builder checks both sources, unpacks each selected archive, builds a single EWZ per release and tests extraction on every target. It refuses to overwrite an existing package or checksum file. The [expected output digests](history-SHA256SUMS) identify the exact tested builds. Review any discrepancy before running a package.

For a trusted build, append `--install /path/to/ewiz-next` to the second command. This requires the foreground runner. The test installs matching packages in disposable profiles, compares the registered identity and bytes, requests command help where applicable, then removes the managed copy and rechecks the input. Other platforms get a checksum check only. The three published StartWiz bootstraps are outside this command. Use `ewiz test FILE --json` to examine those without launching the installer.

### What changes in a repackaged release

- A command-only release gains a [small native launcher](terminal/main.go). On Linux it needs GNOME Terminal, Konsole, xterm or the system terminal alternative. On macOS it requests Terminal. On Windows it uses a console. Type one argument per line, then a blank line and confirm the displayed arguments. The helper passes them directly to the original command. StartWiz 0.2 uses its native picker. ShellWiz receives `--preview` explicitly.
- The terminal runner uses an adjacent copy of the archived command. Early SearchWiz releases keep the FindWiz ID. ExeWiz kits omit the four separate demonstration EWZ files. No build adds a target the publisher omitted.
- CoreWiz includes a local source viewer and the original Rust crates. DesignWiz includes the gallery. DocWiz and early StartWiz entries use explicit index filenames so local links work with file URLs. The StartWiz catalog's remote downloads still require network access.
- These files use the existing native payload and web formats. The [native source study](https://github.com/BatchRouter/ExeWiz/tree/0d80da04ca2442cabc5bafed612fd432260e3bb8/research) measures a separate path that compiles reviewed source on each host.

## Include EWZ in a new native release

Run the [shared action](action.yml) on Ubuntu x64 with Python 3.11 or later after the product checks its release tag, verifies the native archives and writes the initial checksums. Pin the action, `BatchRouter/ExeWiz/scripts/ewz`, to the full reviewed ExeWiz commit. ExeWiz's own release uses it from the checkout. Set the required `product` input to the canonical project name. The optional `directory` input defaults to `dist`.

The action reads the checkout's package or workspace version from Cargo.toml, or from package.json for DesignWiz. On a tag it requires an exact match. Every staged file must appear once in the existing SHA256SUMS, or SHA256SUMS.txt for SpaceWiz. The product workflow owns the allowed asset list, architecture checks and smoke tests. The action uses the [catalog](releases.json) for platform and filename conventions and for a verified ExeWiz packager. It takes the app bytes exclusively from the current build, verifies every extracted target and adds `PRODUCT-Setup.ewz` to the final checksums. It refuses to overwrite an installer. It never runs the packaged application or publishes a release.

To reproduce that step from a product checkout with a freshly assembled release, run the following command using GrepWiz as an example. A predownloaded packager cache has the same layout as the offline archive cache above.

```sh
python3 -IB ../ExeWiz/scripts/ewz/release/build.py GrepWiz dist --kit-cache /path/to/archives
(cd dist && sha256sum -c SHA256SUMS)
```

Upload the verified directory once. The publisher must require the EWZ file, validate its digest with all other assets and keep the original tag and branch checks. Public download links should point to a specific release once the files are available.

### Libraries and offline guides

CoreWiz presents its release crate in an offline source viewer. DocWiz opens the packaged site. DesignWiz opens the gallery and leaves the npm and icon packages as separate downloads. The action requires all original files in the manifest, including both separate DesignWiz downloads. It reuses the [historical builder](history.py) to prepare offline links. These EWZ files require a browser.
