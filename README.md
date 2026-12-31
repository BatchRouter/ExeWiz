<p align="center"><img src=".github/wiz-mark.svg" width="96" height="96" alt=""></p>
<h1 align="center">ExeWiz</h1>
<p align="center">Open, install and build portable .ewz applications and games.</p>

ExeWiz combines your existing desktop builds, runs portable Lua and WebAssembly commands, or opens a browser game from one `.ewz` file. Recipients install ExeWiz once, then double-click an `.ewz` file to run it like any program. Authors keep their own interface, engine and build tools.

**[Download the 0.5.6 developer preview](https://github.com/BatchRouter/ExeWiz/releases/tag/v0.5.6)** · [Website](https://batchrouter.github.io/ExeWiz/) · [BatchRouter](https://batchrouter.com)

The Linux desktop uses `zbus` 5.19.2 and `zvariant` 5.15.2 for accessibility over D-Bus. These versions include the fixes for [RUSTSEC-2026-0724](https://rustsec.org/advisories/RUSTSEC-2026-0724.html), [RUSTSEC-2026-0740](https://rustsec.org/advisories/RUSTSEC-2026-0740.html) and [RUSTSEC-2026-0741](https://rustsec.org/advisories/RUSTSEC-2026-0741.html).

## Install

Choose the kit for your computer. Each download contains only the desktop launcher, the terminal builder, this README and the licence notices. The offline handbook is a separate download on the release page. You can try it without administrator rights or a background service. Windows and Linux preview binaries are unsigned. The macOS apps are ad-hoc signed, and Gatekeeper may block the downloads. Interactive Finder launch and file association still need review on both Mac architectures. Check the [release checksums](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/SHA256SUMS) before opening any kit and keep your system's security checks enabled.

| Operating system | Preview downloads |
|---|---|
| Windows | [x64 ZIP](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-windows-x64.zip) · [ARM64 ZIP](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-windows-arm64.zip) |
| Linux | [x64 tarball](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-linux-x64.tar.gz) · [ARM64 tarball](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-linux-arm64.tar.gz) |
| macOS 13 or later | [Intel tarball](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-macos-x64.tar.gz) · [Apple silicon tarball](https://github.com/BatchRouter/ExeWiz/releases/download/v0.5.6/ExeWiz-0.5.6-macos-arm64.tar.gz) |

**Windows**. Open PowerShell in your download folder. Substitute your archive name in the commands if you downloaded the ARM64 kit. Compare the hash with its entry in `SHA256SUMS`.

```powershell
Get-FileHash .\ExeWiz-0.5.6-windows-x64.zip -Algorithm SHA256
```

Extract the ZIP to a new folder and launch the desktop app.

```powershell
Expand-Archive .\ExeWiz-0.5.6-windows-x64.zip -DestinationPath .\ExeWiz-0.5.6
Set-Location .\ExeWiz-0.5.6
.\ewiz.exe --version
.\ExeWiz.exe
```

**Linux**. In Bash, download the tarball and `SHA256SUMS` to the same folder. Substitute your archive name in the commands if you downloaded the ARM64 kit. The desktop launcher requires a graphical session.

```sh
grep -F '  ExeWiz-0.5.6-linux-x64.tar.gz' SHA256SUMS | sha256sum --check - &&
  mkdir ExeWiz-0.5.6 &&
  tar -xzf ExeWiz-0.5.6-linux-x64.tar.gz -C ExeWiz-0.5.6 &&
  cd ExeWiz-0.5.6 &&
  ./ewiz --version &&
  ./ExeWiz
```

**macOS**. In Terminal, run `shasum -a 256` with your downloaded tarball and compare the result with `SHA256SUMS`. Extract the tarball to a writable folder and open `ExeWiz.app` from that folder. The terminal builder is `./ewiz`. See the [macOS testing guide](docs/macos-testing.md) for what the preview checks cover.

The kits leave file associations alone. Open `ExeWiz` with no file and choose **Enable double-click** to register this copy for your account, or use the installer from the release page, which does that for you. Then double-click any `.ewz` file to run it. For the interactive terminal builder, run `./ewiz tui` in the extracted folder.

## Quick start

### Build your first portable app

Open a terminal in a writable folder and run `ewiz --version` to check that the command is on your PATH. If you extracted a portable kit, open the terminal in the kit folder and replace `ewiz` with `./ewiz` or, in Windows PowerShell, `.\ewiz.exe`.

The kit includes a built-in Lua starter. It needs no separate compiler. Use new names if you have tried the example before.

```sh
ewiz new Counter --language lua
ewiz doctor Counter
ewiz dev Counter
ewiz build Counter --universal -o Counter.ewz --test
ewiz run Counter.ewz
```

Approve your own example to see a count that survives closing and reopening the same file. The development run uses a separate preview. For a graphical game, try `ewiz new Arcade --language web` and `ewiz build Arcade -o Arcade.ewz --test`.

**Trust boundary.** Only use `build`, `dev`, `stage` and `dotnet` on projects you trust. Build systems can download dependencies and execute project scripts. Doctor and package tests do not run the app. A successful static report cannot certify runtime compatibility on a different machine.

## Features

In builds with DesignWiz 0.9 or later, settings groups have borders by default. To hide them in ExeWiz and other compatible Wiz apps, turn off **Show settings borders** in [ShellWiz](https://batchrouter.github.io/ShellWiz/) under **Themes**.

### Where to start

Download `ExeWiz-Manual.html` from the release page and open it in a browser to read the entire handbook offline. Search by heading or use the browser's Find command to search the text. The example sources are included in the handbook and in the `examples` folder of this repository.

| I want to… | Go here |
|---|---|
| Play the demo or open a file someone sent me | [Open your first package](#open-your-first-package) |
| Use the keyboard or automate a build | [Terminal guide and command reference](TERMINAL.md) |
| Create a project or use a compiler | [Build adapters and target collection](docs/build.md) |
| Diagnose a project before building | [Compatibility Doctor](docs/doctor.md) |
| Run a Lua or WebAssembly program | [Portable runtime guide](docs/portable.md) |
| Add saves, settings or desktop services | [Optional SDK and language bindings](docs/sdk.md) |
| Export from a game engine | [Godot and Unity](docs/engines.md) |
| Combine builds from different machines | [Self-hosted workflow and manual collection](docs/distributed.md) |
| Package shared assets and larger games | [ZIP64 and size limits](docs/storage.md) |
| Create a browser game from an empty folder | [Build a small game with HTML and JSON](docs/packaging.md#build-a-browser-game) |
| Bundle existing desktop software | [Native targets, example layouts and recipe fields](docs/packaging.md#package-native-builds) |
| Publish a C# project for all six targets | [Use the optional .NET build command](docs/dotnet.md#optional-publish-helper) |
| Reduce download size | [Try ZipWiz compression and compare results](docs/compression.md) |
| Publish signed updates or test two versions locally | [Signing, updates and recovery](docs/updates.md) |
| Fix a launch, installation or storage problem | [Troubleshooting](docs/troubleshooting.md) |
| Build ExeWiz itself | [Platform build and distribution notes](packaging/README.md) |
| Test on a Mac without owning one | [Hosted Mac checks and Finder test plan](docs/macos-testing.md) |
| Understand what the launcher verifies and stores | [Package format and runtime](ARCHITECTURE.md) |

### Open your first package

With the source build, run a native command in the foreground with `ewiz Tool.ewz -- --help`. See [terminal launch and approval](TERMINAL.md#run-a-native-app-in-the-foreground) for scripting and packaging details.

Extract both executables into a writable folder. The sample sources and recipes are in the repository. If you have the source code, [build the tools](#build-from-source) first.

| Preview kits | Runner and package tools | Terminal tool |
|---|---|---|
| Windows x64 and ARM64 | `ExeWiz.exe` | `ewiz.exe` |
| Linux x64 and ARM64 | `ExeWiz` | `ewiz` |
| macOS Intel and Apple silicon | `ExeWiz.app` | `ewiz` |

#### Open a package

1. Double-click an `.ewz` file, such as the `Counter.ewz` you built above. ExeWiz checks the archive, every file hash and, for signed packages, the signature. A damaged or tampered file stops here with an error message.
2. The first time, a small dialog names the package and says whether it is signed and what it will do. Choose **Yes** to run it. ExeWiz remembers that answer for this exact file, so later double-clicks open it straight away.
3. The app starts. A Lua or WebAssembly command shows its output in a small ExeWiz message, a browser app opens in your default browser and a native build runs as itself.
4. Close the app. ExeWiz keeps a verified working copy for reuse. The original package stays where you put it.

ExeWiz shows no window of its own when it runs a package. Opening ExeWiz without a file shows the package tools instead.

For software from other people, check the source independently. A passing package test establishes integrity and extractability. It cannot establish that the code is safe. Native programs run with your account's permissions. Browser apps may access the network.

#### Make double-click work

The Windows, macOS and Linux installers register `.ewz` and `.ewiz` for you. With a ZIP or tarball kit, open ExeWiz without a file and choose **Enable double-click** on the **Make** page or in **Settings**. This registers ExeWiz for the current account. If the OS asks which application to use, choose ExeWiz. No persistent service is needed. Use **Settings → Remove association** to disconnect the handler. Existing installations are retained.

The preferred extension is `.ewz`. Earlier `.ewiz` files use exactly the same format. If you already registered the 0.1.0 launcher, open the new ExeWiz and enable double-click again to register both extensions. No repacking is required.

On a first open, ExeWiz asks once before running the package. Answer **Yes** only if you trust where it came from. Approval is tied to the path and exact package bytes. Moving, renaming or independently replacing a file asks again. To withdraw approval or turn on signed updates, run `ewiz forget <file>` or open ExeWiz, choose **Open package**, change the settings and choose **Save preferences**. On Windows and Linux, `ExeWiz --manage <file>` opens that review screen directly. On macOS, use **Open package**: the app bundle passes only the package path through to ExeWiz.

#### Keep an installed copy

Most packages need no installation: double-clicking runs them. To keep a managed copy with a menu shortcut, open ExeWiz, choose **Open package**, select a package built with `--install` and choose **Install**. A package built in install mode, such as a vendor's `*-Setup.ewz`, also runs directly on a double-click: its own setup program starts after the same one-time question.

Use `ewiz list --inventory` to show installed versions. It checks each archive’s SHA-256 against its installation receipt, validates the manifest and checks any signature. An unchanged archive does not need to be unpacked. Missing or stale receipts trigger full inspection. A damaged package stops the inventory so a store cannot mistake it for an absent app.

Inventory results omit execution and update permissions. Use `ewiz list` for a full review of installed copies.

| Action | What changes |
|---|---|
| **Play** or **Run** | Opens the selected payload using a verified working folder. The source file remains your portable copy. |
| **Install** | Keeps a verified copy under your user profile, approves that copy for direct launch and adds a menu shortcut when integration is available. You can move the original afterward. |
| **Library → Manage** | Reviews the installed copy. You can change launch approval and, when supported, its update preferences. |
| **Remove… → Remove** | Removes the managed package and its shortcut. ExeWiz preserves your original file and leaves changed or busy runtime files in place. |

The Linux system package and Windows installer supply the launcher for shortcuts. On macOS, drag ExeWiz.app into Applications first. An existing per-user registration takes precedence on Linux and Windows. If you use a portable launcher, enable file integration before installing a package.

Installation in ExeWiz manages a package for one account. If the payload is another installer, running it can make its own system changes. Use that software's own uninstaller for changes outside ExeWiz.

### Create a package

Choose the input that matches your app. A browser project contains a local HTML entry and its assets. A native project contains separate builds for each required operating system and processor. A Windows executable alone cannot supply the Linux and Mac builds.

#### Fastest route from a terminal

Run these commands from the root of an ExeWiz source checkout in PowerShell, Bash or Zsh. The checkout contains the `examples/` folder. Use `ewiz` on your PATH or substitute the full path to the executable from your kit. Use a fresh output filename each time.

```sh
ewiz quick examples/Orbit --id org.example.myorbit -o MyOrbit.ewz --test
ewiz quick examples/Orbit --id org.example.myorbit --install -o MyOrbit-Setup.ewz --test
ewiz test MyOrbit.ewz --json
```

The first command makes a run-first file, the second makes an install-first file, and the third produces a machine-readable report. The Orbit sample game has one web entry, `index.html`. A successful report has `"ok": true`, `"executed": false` and a `web` result. To actually play the copy you just made, use `ewiz run MyOrbit.ewz` and approve the prompt.

#### Smaller downloads

ExeWiz shares identical assets across platform builds automatically. For extra compression, select **Try ZipWiz compression** in the desktop builder, toggle **ZipWiz compression** in the terminal editor or add `--compression zipwiz` to `quick`, `build` or `pack`. The builder compares complete package sizes and keeps the smaller file. The extra pass costs build time and temporary disk space. Check the [launcher version](docs/storage.md) shown by the builder. Shared files, large packages, Lua and WASI require ExeWiz 0.4 even with standard compression.

#### C# and other languages

Any language or engine can use the [native recipe](docs/packaging.md#package-native-builds) with its published binaries. No ExeWiz SDK is required. The optional [C# helper](docs/dotnet.md) calls the .NET SDK for each target, prepares unsigned Mac preview bundles and leaves a recipe for review. Only publish projects you trust, as MSBuild can execute project code.

```sh
ewiz dotnet examples/dotnet/HelloWiz/HelloWiz.csproj -o dist/hello-publish --id org.exewiz.hellowiz --install
ewiz pack dist/hello-publish/recipe.json -o dist/HelloWiz.ewz --compression zipwiz --test
```

#### Guided terminal builder

Start `ewiz` or double-click `ewiz.exe` in Windows Explorer. To open the example directly, use `ewiz tui examples/Orbit`.

1. Choose **Browser game or app** or **Native application**. Use **F2** in a folder field to browse.
2. Move between fields with the arrow keys or **Tab**. Press **Enter** to edit a field or switch the default action. **Ctrl+U** clears a text field.
3. Set a stable app ID and version. Keep output files outside the source folders. Use **S** to save a JSON recipe for the next release.
4. Press **C** to check inputs, then **B** to build and test. Read the report for the files and bytes staged for each target.
5. Press **R** to request a local test run or **I** to request installation. **Y** confirms. **Enter** cancels this prompt. A run from the report uses the exact tested version and preserves normal update settings.

The [terminal guide](TERMINAL.md) covers every command, non-interactive use and JSON output.

#### Graphical packager

Open **Pack**, select the package type and enter the name, version and default action. Expand **Package ID and updates** to choose an ID and optionally sign the release. Select the clean release folder and entry for each build. **Check coverage** validates the inputs. **Create .ewz…** writes a new file. The application inside can use any interface.

**Everything under a source folder can ship**, including hidden assets. Package a clean export. Leave out personal data, build caches, private keys, credentials and unrelated files. The [authoring guide](docs/packaging.md) includes complete examples and format limits.

### What runs where

| Input | Required coverage | Checks before launch |
|---|---|---|
| Browser | One `web` payload | Local `.html` entry with markup and its packaged files. The browser must support the app's local-file behavior. |
| Lua | One `lua` payload | Lua 5.4 UTF-8 command with limited libraries, text output and optional saves |
| WebAssembly | One `wasi` payload | Core module with a WASI Preview 1 command entry, limited memory and text output |
| Windows | `windows-x64` and `windows-arm64` | Matching 64-bit PE executables |
| Linux | `linux-x64` and `linux-arm64` | Matching little-endian 64-bit ELF executables |
| macOS | `macos-x64` and `macos-arm64` | App bundle metadata and matching Mach-O code. One universal bundle can fill both slots. |

A universal native package needs all six native builds. For a smaller set use [platform-specific packaging](docs/packaging.md#platform-specific-releases) with ExeWiz 0.5.0 or later. A portable package supplies exactly one of `web`, `lua` or `wasi`. Validation checks the archive, payload hashes, declared builds, entry headers and any signature. `ewiz test` also extracts each build temporarily and checks the result. It never launches the payload.

Real app behavior depends on the OS, libraries, browser, graphics drivers and hardware. Test each release on the machines you intend to support. Version 0.4 uses portable ASCII paths and regular files. Bundles dependent on symlinks, including many Mac frameworks, need a different distribution route until the format supports them.

### Optional updates

Updates are **off by default** and use separate preferences for a portable file and its installed copy. If the publisher included a signed update source, choose **Check and update** for a one-time update, or select **Update automatically when opening** and save the preference. Automatic checks run on launch. There is no background polling.

The new package must keep the original ID, display name, signing key, mode, update source and supported targets and have higher version precedence. The preview downloads the complete file. If an automatic check fails, the launcher attempts to open the existing verified copy. Unsigned packages cannot offer in-place updates.

For publishers, an update source enables signing with a key stored in your ExeWiz profile. Back it up privately before releasing. The [update walkthrough](docs/updates.md) demonstrates two signed versions locally without requiring a hosting service.

### Storage and recovery

| Platform | Usual ExeWiz profile |
|---|---|
| Windows | `%LOCALAPPDATA%\ExeWiz` |
| Linux | `$XDG_DATA_HOME/ExeWiz` or `~/.local/share/ExeWiz` |
| macOS | `~/Library/Application Support/ExeWiz` |

The profile contains `apps` for managed copies, `receipts` for approval and update choices, and `runtime` for extracted working folders. On Linux, a browser installed as a Snap or Flatpak cannot read the profile, so browser apps are extracted into an `ExeWiz` folder among that browser's own files. When ExeWiz detects a changed working folder, it can move that tree into `saved` before recreating clean files. It does not merge changes into the next version. Authors should keep lasting data in their app's normal user-data folder. Browser storage belongs to the browser.

If a game seems to have lost a save, check the app's own data, the original browser profile, `saved` and any retained `runtime` folder before clearing anything. Publishers must also protect `publisher.ewiz-key`. See [storage and troubleshooting](docs/troubleshooting.md).

## Research and benchmarks

Open the [suite checklist](research/suite/goal.md) for the 20-project audit and release work. The [six-host test table](research/results/README.md#network-checks-on-six-hosts) shows language coverage, frame timings and outstanding checks.

Start with the [research library](research/README.md) for the compiler studies, language roadmap and [archived platform results](research/results/README.md).

Start with the [C++ reference goal](research/reports/Orbit%20C++%20qualification.md) and its [83-case checklist](research/reports/Orbit%20case%20checklist.md).

The [C++ experiment](research/reports/Native%20mobile%20builds.md) builds [Orbit Lab](tests/orbit/README.md) from the same source package on Linux, Windows, macOS, Android and iOS. The guide separates build checks, virtual-device tests and physical installation.

Browse the [SDK languages](sdk/README.md) and [standalone test projects](tests/apps/README.md). Try the [Tally SDK lab](sdk/conformance/README.md) to compare eight implementations of the same small app. The experimental launcher recognizes fixed source samples and builds them locally. Read [the native execution study](research/reports/Native%20execution%20for%20ExeWiz.md) and [the test plan](research/reports/Testing%20native%20EWZ%20applications.md) for the results and limits.

For a program outside the built-in samples, try [Sum in Rust, C, C++, Go or C#](research/native/sum/README.md). The development command `ewiz lab run-source` accepts a reviewed source package and its expected digest. It builds with a local compiler and forwards terminal input and arguments. Only use trusted code. The compiler and program have your account’s permissions.

A prebuilt native executable was fastest in our [Linux launch test](research/launch.md). The same short Rust workload took a median 2.79 ms natively, 6.70 ms with locally precompiled WebAssembly and 53.87 ms when Wasmtime compiled it on each launch. These timings exclude package verification. See the [compression comparison](docs/compression.md) for download sizes.

## Build from source

Use current stable Rust, Git and native build tools. The desktop uses a pinned revision of the Wiz UI from [DesignWiz](https://github.com/BatchRouter/DesignWiz), and ExeWiz takes small shared helpers from [CoreWiz](https://github.com/BatchRouter/CoreWiz). The package builder uses pinned [ZipWiz](https://github.com/BatchRouter/ZipWiz) libraries. A first build needs access to these dependencies. From the source root, run the following.

```sh
cargo build --release --locked
cargo test --release --locked
cargo fmt --all --check
cargo clippy --locked --all-targets -- -D warnings
cargo run --release --locked --bin ewiz -- check examples/orbit.json
```

The executables are in `target/release` unless you override the target directory. To build just the terminal tools, use `cargo build --release --locked --no-default-features --bin ewiz`. To create a native test kit, run `./packaging/preview.ps1` from Windows PowerShell or `bash packaging/preview.sh` from Linux or macOS. See [platform packaging](packaging/README.md) for the offline manual, Finder bridge, dependencies and distribution checks.

The Mac workflow is manually triggered. It is designed to build separate Intel and Apple silicon kits, verify each bundle and exercise the CLI on macOS. A Finder double-click, the user-facing trust prompts and real app behavior still need an interactive Mac session. The [Mac testing guide](docs/macos-testing.md) explains how to record each result separately.

To see changes in the window while you write them, use [live mode](https://github.com/BatchRouter/CoreWiz/blob/dev/AI/instructions/live.md) from CoreWiz.

## The Wiz family

[StoreWiz](https://batchrouter.github.io/StoreWiz/) installs and updates `.ewz` apps from a public library. Browse the [Wiz catalog](https://batchrouter.github.io/StartWiz/) or explore the shared [CoreWiz](https://github.com/BatchRouter/CoreWiz) desktop components. ExeWiz uses [ZipWiz](https://github.com/BatchRouter/ZipWiz) for optional compression. Read the [compression comparison](docs/compression.md) and [shared storage guide](docs/storage.md) for what the size measurements cover.

## License

### License and support

ExeWiz is available under the [Apache License 2.0](https://github.com/BatchRouter/ExeWiz/blob/main/LICENSE). See [NOTICE](https://github.com/BatchRouter/ExeWiz/blob/main/NOTICE) and the bundled third-party notices. Use [GitHub issues](https://github.com/BatchRouter/ExeWiz/issues) for bugs and the [private reporting form](https://github.com/BatchRouter/ExeWiz/security/advisories/new) for security issues.
