<p align="center"><img src="../site/assets/exewiz.svg" width="48" height="48" alt=""></p>

# Build and distribute ExeWiz

This guide is for maintainers building the launcher and terminal tools. For packaging **your own** application, go to [the app authoring guide](../docs/packaging.md). To open an existing package, use the [quick start](../README.md#open-your-first-package).

## Build a local preview

Start from the source checkout or extracted source archive. A binary kit already contains the compiled executables, examples and guides. It does not contain the whole Rust project.

| Host | Build prerequisites | Package command | Expected artifact |
|---|---|---|---|
| Windows | Git, stable Rust, native C++ build tools and Windows SDK for the chosen toolchain, PowerShell and `tar.exe` | `./packaging/preview.ps1` | `dist/ExeWiz-0.5.4-windows-x64.zip` on x64 |
| Linux | Git, stable Rust, C/C++ toolchain, linker, development headers for the desktop build, Bash and tar | `bash packaging/preview.sh` | `dist/ExeWiz-0.5.4-linux-x64.tar.gz` on x64 |
| macOS | Git, stable Rust, Apple's Command Line Tools with Swift, macOS SDK and signing tools | `bash packaging/preview.sh` | One `dist/ExeWiz-0.5.4-macos-*.tar.gz` for the current host |

Use a native Rust toolchain for the machine doing the build. Avoid cross-compilation overrides for these scripts. A first build needs access to the locked crates and the pinned [CoreWiz](https://github.com/BatchRouter/CoreWiz), [DesignWiz](https://github.com/BatchRouter/DesignWiz) and [ZipWiz](https://github.com/BatchRouter/ZipWiz) sources. Use `cargo build --release --locked` if you only need binaries. For terminal-only development, add `--no-default-features --bin ewiz`. The default executable is the desktop GUI. Its Windows executable and macOS app bundle include the ExeWiz icon. Run `cargo run --release --locked --bin ewiz -- --help` for the terminal interface.

Both packaging scripts run the release tests and archive only the launcher, the terminal tool, `README.md` and the licence notices. Sample sources, SDK helpers, engine integrations and the guides stay in this repository so the kit stays small. They refuse to replace a kit with the same name. Set `EXEWIZ_PREVIEW_DIR` to a separate absolute output directory to keep multiple builds. Keep it outside `examples/Orbit`. The Windows script also accepts `-OutputDirectory`. The Mac script uses the architecture of the native shell. A translated terminal can select the wrong CPU.

### Include a searchable offline handbook

The kit carries no guides. Generating `ExeWiz-Manual.html` is optional, and it is published as its own release download beside the kits. Its build needs Python 3.10 or later and `markdown-it-py`. The finished file needs only a browser. The generator verifies local links and heading anchors and embeds the examples, SDK sources and integration templates. Run it from the source directory in a disposable Python environment.

**Windows PowerShell**

```powershell
python -m venv .venv-docs
./.venv-docs/Scripts/python.exe -m pip install --require-hashes -r packaging/requirements.txt
./.venv-docs/Scripts/python.exe scripts/build_manual.py
```

To have the Windows packaging script generate it next to the kit, run `./packaging/preview.ps1 -Manual` in a shell where `python` resolves to that environment. Either way it ends up as the standalone `dist/ExeWiz-Manual.html`.

**Linux or macOS**

```sh
python3 -m venv .venv-docs
.venv-docs/bin/python -m pip install --require-hashes -r packaging/requirements.txt
.venv-docs/bin/python scripts/build_manual.py
PATH="$PWD/.venv-docs/bin:$PATH" EXEWIZ_BUILD_MANUAL=1 bash packaging/preview.sh
```

`packaging/requirements.txt` pins both Python packages by hash. After changing `packaging/requirements.in`, regenerate it with the command in its header.

If generation reports an unknown link or missing heading, update the relevant Markdown link. New chapters belong in `PAGES` in `scripts/build_manual.py`. Check the manual offline and test its navigation at a narrow window width before sharing it.

## Verify the archive

1. Extract the kit into a fresh directory, ideally one containing spaces. Run `./ewiz --version` and confirm the expected version.
2. Run `./ewiz test Orbit.ewz --json` and `./ewiz test Orbit-Setup.ewz`. Check the matching app IDs, web targets, entry files and different default actions.
3. Rebuild the example with `./ewiz pack examples/orbit.json -o Rebuilt.ewz --test`. Compare the digest with the kit's run-first sample when using the same build and source data.
4. Open the terminal builder, save a recipe and test an intentionally invalid entry. In the GUI, check review, launch, remembered approval, installation and removal on a disposable account.
5. Use the [update rehearsal](../docs/updates.md#run-a-local-update-rehearsal) to check portable and managed copies independently. Check the [Mac test plan](../docs/macos-testing.md) on both processor families before claiming Mac support.
6. Record the commit, OS, CPU, kit digest and failures. Production signing, publication and deployment are separate actions.

## Windows

Ship ExeWiz.exe and ewiz.exe. Open ExeWiz.exe from a trusted folder and use the file integration control. ExeWiz copies the GUI to its per-user launcher folder, registers .ewz and .ewiz as available file associations and leaves an existing default intact. Use Settings or Open with if you prefer a different default. Installed apps can add a Start menu shortcut under ExeWiz when the handler is installed.

Sign release binaries using Authenticode. Packages or executable contents downloaded from the web can trigger Windows security prompts. Run from a storage volume that supports the NTFS security zone stream. Never remove the stream to resolve a launch failure.

## Linux

Build ExeWiz and ewiz on a supported distribution with the intended glibc baseline. The GUI uses the system desktop display and file picker. Install xdg-utils and shared-mime-info with your usual package manager. Most desktop distributions include both. A double-click shows its first-run question and errors through zenity; without zenity the question cannot appear and the package does not run. The .deb and .rpm recommend it. The optional desktop-file-utils package adds a desktop application cache.

Run ExeWiz and use the file integration control. This writes a user launcher under ExeWiz's data directory and registers a desktop entry and MIME definition covering both extensions under the current user's XDG data directory. Existing file handlers remain the user's choice. An installed app can add a separate applications menu entry.

## macOS

For a local build on macOS 13 or later, install Apple's Command Line Tools and stable Rust. In the source folder run `bash packaging/preview.sh`. Extract the resulting archive in `dist`, open **ExeWiz.app** once and choose **Enable double-click**, then build and double-click a package, for example with `./ewiz new Hello --language lua` and `./ewiz build Hello -o Hello.ewz`. The first-run question is a native alert from the `ExeWiz-ui` helper and still needs checking on a real Mac. The script runs the Rust tests and invokes the bundle script for this Mac. Interactive Finder launch and file association still need review on both Mac architectures.

Build ExeWiz and ewiz for each Apple architecture, or use lipo to combine the two GUI binaries before bundling a universal copy. Run the following on a Mac with Apple's Command Line Tools from the source checkout.

    bash packaging/macos/bundle.sh /absolute/path/to/ExeWiz /absolute/path/to/output

The script builds ExeWiz.app with a native Finder file-open bridge. Open that bundle and enable file integration to register a per-user copy under Applications. Installed app shortcuts are .ewiz links in Applications/ExeWiz Apps. Finder's Open With control selects the default handler for each extension.

Supply a .app bundle for each macOS native target. A universal bundle can fill both architecture slots.

The script uses ad-hoc signing for local development. To distribute publicly, set EXEWIZ_MAC_SIGNING_IDENTITY to a valid Developer ID Application identity, submit the signed distribution archive for Apple notarization and staple the ticket to the delivered bundle where applicable. Use the same native signing and notarization practices for bundled Mac payloads. Validate Finder launch and offline verification on fresh macOS systems before distributing.

## Supported behavior

The launcher has no background service and asks before running a newly seen package. Opening a game using the browser still requires a browser or other suitable default HTML handler. Local web games should use ordinary local assets. Browser file-origin restrictions vary, and scripts that rely on a remote server or cross-file fetches may need their own hosting.

The Linux desktop handler and macOS Finder association depend on the user's actual desktop session. Windows may show a default-app prompt. If no association is active, open the package from the desktop app. Disabling file integration preserves installed packages and the launcher files used by their menu entries. On macOS, Finder can rediscover a bundle that remains in Applications.

[Back to the README](../README.md) · [Test on macOS](../docs/macos-testing.md) · [Technical reference](../ARCHITECTURE.md)

## Prepare a complete release

Run the [release workflow](../.github/workflows/release.yml) manually for a rehearsal. It assembles the current commit's two x64 kits, four additional kits and six platform installer jobs into one artifact. The platform installers remain available for first installation. Opening `ExeWiz-Setup.ewz` already requires a compatible launcher.

The job keeps each artifact in its own directory. [Release staging](../scripts/stage_release.py) checks all six kit archives against their original manifests, compares the six handbook copies and requires eight native installers. It includes the two installation scripts from the checkout. The pinned CoreWiz action builds the EWZ from the six verified kits. The resulting `SHA256SUMS` covers 18 downloads. Test the actual files in disposable profiles and check platform signing and user prompts before promotion.

For a local rehearsal, unpack the twelve workflow artifacts under `incoming/`, each in its original artifact directory. Start with no `dist/` directory, use Python 3.11 or later and check out the CoreWiz revision pinned in the workflow alongside ExeWiz.

```sh
python3 -IB scripts/stage_release.py
python3 -IB ../CoreWiz/scripts/ewz/release/build.py ExeWiz dist
(cd dist && sha256sum --check --strict SHA256SUMS)
```

Only a version tag pushed by a maintainer can reach the publisher. The job checks the manifest version and main branch ancestry, verifies the transferred files, creates a new release and compares anonymous downloads against the same manifest. A failed public check requires investigation. Keep existing tags and files intact. The individual installer workflow only produces build artifacts.
