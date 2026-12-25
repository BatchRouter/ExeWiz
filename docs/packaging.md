# Package an app or game with ExeWiz

ExeWiz runs [portable Lua or WASI commands](portable.md), opens a local browser app or picks the right build of a native app from one package. The app keeps its existing interface. People need a compatible ExeWiz on each machine. Once the file type is associated, which the ExeWiz installers do, a double-click verifies the package, asks once for a file this account has not approved, and runs it. No ExeWiz window opens. The formats behind `.ewz` and `.ewiz` are identical. Use `.ewz` for new files.

## Prepare a clean export

Review every file in your export before you distribute it. Folder packaging includes files in subdirectories and hidden files. Keep source control, credentials, signing keys, logs and local configuration outside that folder. ExeWiz refuses common private filenames such as `.env`, `.env.production`, `.git`, `.npmrc` and `id_ed25519`. Filename checks cannot detect secrets embedded in other files.

## Choose a package type

| What you have | What to provide |
|---|---|
| A game or app that opens from a local HTML file | One folder with the HTML entry and its assets. The same payload opens in the default browser on any desktop with a suitable ExeWiz launcher and browser. |
| A short script or WASI command | One `lua` or `wasi` entry. Choose a `.lua` source file or a compiled `.wasm` command. |
| Existing desktop builds | Six native targets covering Windows, Linux and macOS on x64 and ARM64. Each target supplies a complete build folder. One universal Mac app can fill both Mac slots. |

Set the mode to **Run** for an app or game, or **Install** for a package whose payload is a setup program. A double-click runs either one directly: the app, or its setup. The one-time question says **Install** for an install-mode package. A managed library copy is still available from **Open package → Install** in ExeWiz. Install keeps a verified copy in the current user's library and can add a menu shortcut when desktop integration is enabled.

A Windows-only EXE or installer covers its own Windows target. To make a native package, supply equivalent builds for the other targets. ExeWiz opens the entry you provide. An installer launched as an entry can still do its own work, ask for permissions and make changes outside the ExeWiz library. ExeWiz tracks its managed copy and shortcut.

## Build a browser game

The free-standing HTML example below counts clicks and needs no server, libraries or other files. The same workflow works for a folder of local images, audio, scripts and styles.

Create a working directory containing this layout. Copy the preview's `ewiz.exe` to that directory on Windows, or `ewiz` on Linux or macOS. Run commands there. PowerShell, Bash and Zsh accept `./ewiz`. Use a launcher built for the machine on which you are packaging.

```text
Signal-Catch/
  ewiz.exe                 Windows CLI, use ewiz on Linux or macOS
  recipe.json
  browser/
    index.html
```

Save this as `browser/index.html`.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Signal Catch</title>
</head>
<body>
  <h1>Signal Catch</h1>
  <button id="catch" type="button">Catch a signal</button>
  <p id="score" aria-live="polite">Signals caught: 0</p>
  <script>
    let count = 0;
    document.querySelector("#catch").addEventListener("click", () => {
      count += 1;
      document.querySelector("#score").textContent = "Signals caught: " + count;
    });
  </script>
</body>
</html>
```

Save this as `recipe.json`.

```json
{
  "id": "org.example.signalcatch",
  "name": "Signal Catch",
  "version": "1.0.0",
  "mode": "run",
  "sources": [
    {
      "target": "web",
      "root": "browser",
      "entry": "index.html"
    }
  ]
}
```

Open `browser/index.html` in your default browser. Click **Catch a signal** and check that the counter changes. Then build and verify it.

```sh
./ewiz check ./recipe.json
./ewiz pack ./recipe.json -o Signal-Catch.ewz --test
./ewiz test ./Signal-Catch.ewz --json
```

For a one-off package, enter the same details without a recipe. The two commands below make a play-first file and an install-first file, respectively. They share one app ID, so use only one as a managed installation.

```sh
./ewiz quick ./browser --name 'Signal Catch' --id org.example.signalcatch --version 1.0.0 -o Signal-Catch-Quick.ewz --test
./ewiz quick ./browser --name 'Signal Catch' --id org.example.signalcatch --version 1.0.0 --install -o Signal-Catch-Setup.ewz --test
```

Double-click either file, or check it first with `ewiz test Signal-Catch.ewz` or `./ewiz tui Signal-Catch.ewz`. The first double-click asks before it runs. The [Orbit example](../examples/Orbit/index.html) is a larger browser game with the same packaging workflow.

### Make the web build work from a file

- Use local relative references such as `assets/player.png` and `scripts/game.js`. Package the referenced files too. Preserve exact filename case for Linux and case-sensitive Mac volumes.
- Test by opening the exported HTML at a `file:` address with the network disconnected if you promise offline use. Browser rules for local module scripts, `fetch()`, workers and storage vary. Some browser apps need an export with inline code or local classic scripts. Apps that require a server may need a native distribution instead.
- Leave out credentials, project secrets, source maps you do not plan to share and development dependencies. All regular files under the selected folder are candidates for the package, including hidden files and files your app never reads.
- Test saved games or preferences across reopen and upgrade. ExeWiz opens the HTML in the default browser. It does not manage browser storage across different file paths, installations or versions. Offer an explicit save and import option where players need durable or portable progress.

## Package native builds

ExeWiz packages the output of your existing compiler, game engine or CI jobs. For C# applications see the [optional .NET publishing command](dotnet.md). Other languages use the same six folders and recipe contract. ExeWiz never runs a compiler while opening a package.

For a universal release, build and stage the same version for all six targets. Use your normal compiler, release pipeline and native signing process. Gather each app's dependent binaries, resources and notices into that target's portable folder. If your release includes a portable archive or disk image, open it first and select the executable or app bundle from its contents.

A project may be laid out like this. Include only the finished release files in each target folder.

```text
MyApp-release/
  recipe.json
  releases/
  windows-x64/
    MyApp.exe
  windows-arm64/
    MyApp.exe
  linux-x64/
    myapp
  linux-arm64/
    myapp
  macos-x64/
    MyApp.app/
  macos-arm64/
    MyApp.app/
```

| Target | Expected entry and check |
|---|---|
| `windows-x64` | `MyApp.exe` with a 64-bit x64 PE header for a desktop GUI or console executable. |
| `windows-arm64` | `MyApp.exe` with the matching 64-bit ARM64 PE header. |
| `linux-x64` | `myapp`, a linked 64-bit little-endian x64 ELF executable. |
| `linux-arm64` | `myapp`, a linked 64-bit little-endian ARM64 ELF executable. |
| `macos-x64` | `MyApp.app` with an Intel 64-bit Mach-O executable. |
| `macos-arm64` | `MyApp.app` with an Apple silicon 64-bit Mach-O executable. |

For a Mac target, use the bundle's parent directory as `root` and the relative `.app` path as `entry`. ExeWiz reads `Contents/Info.plist` inside the bundle and checks the binary named by `CFBundleExecutable` under `Contents/MacOS/`. A universal bundle must contain both matching slices. For a universal build, change the two Mac records to use the same parent folder and same bundle entry while keeping the distinct `target` values.

Current ExeWiz packages only regular files. It rejects symlinks, including symlinks used inside many signed Mac frameworks. If the bundle depends on links, get a supported regular-file build or distribute that build in its original native format. Leave the original signed bundle intact. See [macOS testing](macos-testing.md) for signing, notarization and Finder checks.

### Reproduce the ZipWiz fixture

The [six-build ZipWiz recipe](../examples/zipwiz.json) packages a real app in Install mode. Copy the recipe outside all six input directories and keep each directory next to it. Use the portable desktop archives from [ZipWiz 0.3.6](https://github.com/BatchRouter/ZipWiz/releases/tag/v0.3.6). Compare downloads with the release's `SHA256SUMS` first.

| Into directory | Extract this archive | Entry in the recipe |
|---|---|---|
| `windows-x64` | `zipwiz-windows-x64-portable.zip` | `zipwiz-desktop.exe` |
| `windows-arm64` | `zipwiz-windows-arm64-portable.zip` | `zipwiz-desktop.exe` |
| `linux-x64` | `zipwiz-linux-x64.tar.gz` | `zipwiz-desktop` |
| `linux-arm64` | `zipwiz-linux-arm64.tar.gz` | `zipwiz-desktop` |
| `macos-x64` | `zipwiz-macos-intel.tar.gz` | `ZipWiz.app` |
| `macos-arm64` | `zipwiz-macos-apple-silicon.tar.gz` | `ZipWiz.app` |

Make sure each entry sits at the path above after extraction. If an archive adds an outer directory, choose the inner folder in the recipe or move its contents into the target directory. The ZipWiz fixture uses the two separate Mac archives. A universal disk image is an alternative distribution artifact. The native entry for ExeWiz would be the eligible `.app` inside it.

Run these commands from the directory containing the copied `zipwiz.json` and your local CLI.

```sh
./ewiz check ./zipwiz.json
./ewiz pack ./zipwiz.json -o ZipWiz-0.3.6.ewz --test
./ewiz test ./ZipWiz-0.3.6.ewz --json
```

For your own builds, use `./ewiz init recipe.json --native` to create a template. Fill in the six roots and entries, then check, pack and test it in the same order. `init` without `--native` creates a one-target web template. It creates a new file and leaves any existing recipe alone.

### Verify runtime dependencies

A matching executable header means the entry looks like a build for the selected target. Test the actual app using the oldest OS versions you plan to support, and on both architectures for each OS you claim to support.

- On Windows, check that the app runs with the intended runtime libraries and without development tools. Install any supported prerequisites using the normal vendor workflow. Keep Authenticode and the OS trust prompts intact.
- On Linux, check the target distribution, libc version, graphics libraries, display server and other shared-library dependencies. Test on a clean machine or VM for each supported baseline.
- On macOS, validate the entire app bundle, its dependent frameworks and native publisher signatures. Test from Finder with Gatekeeper enabled.
- On all platforms, put durable settings and user data in the operating system's standard per-user app-data location or a location selected by the user. ExeWiz may recreate its verified working tree. Changes next to the executable are preserved separately under `saved` when ExeWiz detects them, and they stay separate from the next version. See the [storage and recovery notes](../README.md#storage-and-recovery).

## Recipe reference

The recipe is an authoring file. The packager produces its own manifest and optional signature inside the finished archive. Use UTF-8 JSON with double quotes, no comments and no trailing commas. The reader rejects unknown fields. Except for `update`, include every property below.

| Recipe field | Type and allowed values |
|---|---|
| `id` | Required string. Use a stable app ID such as `org.example.signalcatch`. Maximum 100 ASCII characters. Each dot-separated component starts with a lowercase ASCII letter or digit and can contain lowercase ASCII letters, digits and hyphens. Avoid reserved device names. Keep the ID unchanged between versions of the same app. |
| `name` | Required display string, 1–160 UTF-8 bytes. No surrounding whitespace, repeated spaces, control characters, line separators or text direction characters. |
| `version` | Required semantic version string, up to 100 bytes. Use `1.0.0` or `1.1.0-beta.1`. Tags such as `v1.0.0` and labels such as `latest` are invalid. |
| `mode` | Required string. Use exactly `"run"` or `"install"`. |
| `update` | Optional string or `null`. Omit it or use `null` for no update source. A source must be a stable HTTPS URL with a host and without credentials or a fragment, or an absolute local path ending in `.ewz` or `.ewiz`. Maximum 2,048 bytes. Use a local path to test updates with the same publisher profile. A nonempty source enables signing at build time. Users still control automatic updates on opening. |
| `sources` | Required array of build objects. Supply one `web`, `lua` or `wasi` entry or exactly one of each native target listed above. |

Each build object has three required string fields.

| Build field | Meaning |
|---|---|
| `target` | `web`, `lua`, `wasi` or one of the six native target names in the table above. Names are case-sensitive. |
| `root` | Folder containing the files for this target. In a saved recipe, a relative root is relative to the directory that contains the recipe. An absolute path works on the machine where it exists. Prefer relative roots for shared recipes and use forward slashes even on Windows, such as `assets/windows-x64` or `C:/Release/windows-x64`. |
| `entry` | Path inside that target's root. Use forward slashes, a relative path, and the same letter case on disk. A web entry must be nonempty `.html` with markup. See the native table for executable and bundle requirements. |

A relative CLI argument such as `./browser` in `quick` or `-o Releases/App.ewz` is relative to the current terminal directory. A relative `root` *inside* the recipe is relative to the recipe directory. `entry` is always relative to its own root. An update file path inside a recipe must be absolute even when the source roots are relative. The output folder must already exist and sit outside every source root. The packager refuses to overwrite an existing output.

The CLI `quick` command fills in the name from the selected folder, a generated local ID based on the name, version `1.0.0`, mode `run` and entry `index.html`. Set `--name`, `--id`, `--version`, `--install` or `--entry` as needed. Set an explicit stable ID when sharing your app. Saved recipes require their displayed values. The output path and `--sign` are build choices and have no corresponding fields in the recipe. See [signed releases and updates](updates.md).

### Portable paths and package limits

- Use portable ASCII path components under each root. An internal space is allowed. Leading or trailing spaces, trailing dots, empty components, `.` and `..` are refused. Avoid `" < > : \ | ? * ~` in filenames and reserved Windows device names such as `NUL` and `COM1`, even with an extension.
- Keep relative paths within 240 bytes and 32 directory levels. Use different names for items that would otherwise collide on a case-insensitive filesystem, such as `Sprites` and `sprites`.
- ExeWiz refuses symlinks, junctions and other reparse points, and special files. Keep package files, private signing keys, credentials and unpublished content outside the input folders. Empty directories are omitted. Have the app create any empty data directories it requires.
- See [package limits and shared assets](storage.md#storage-limits). The 0.4 launcher supports larger format 3 packages. File count and expanded bytes are measured for all declared targets.

## Use the terminal or desktop creator

Both builders can [try ZipWiz compression](compression.md) and keep the smaller file. Use the version in the build report to select a compatible launcher. Even standard compression can require 0.4 when data is shared.

In the terminal, open `./ewiz tui`. Choose **Browser game or app** for one HTML folder, **Native application** for six builds, or **Open a recipe** to continue an existing project. Fill in the app details and folder paths. **C** checks the inputs, **S** saves a JSON recipe, and **B** builds and tests. Use **Test a package** to retest a finished file, or **T** from its report. **R** and **I** ask to run or install after you approve. A draft belongs to the current session, so save its recipe for repeat builds. See the [terminal guide](../TERMINAL.md).

In the desktop app, choose **Pack**, then **Browser game or app** or **Native builds**. Enter the display name and version, choose the default action, and expand **Package ID and updates** to set a stable ID or signing preferences. Select each required build folder and entry. Choose **Check coverage**, then **Create .ewz…** and a fresh output filename. For the all-target extraction report, open the resulting package in the terminal tester or run `./ewiz test`.

## Release checklist

1. Check the recipe, build to a fresh filename and test all targets. `inspect` shows verified metadata and digest. `test` also stages one target at a time in private temporary storage, verifies it and removes the staged files. Allow enough space for the largest expanded target.
2. In automation, require successful exit status from `test --json` and compare the reported target list against what you intend to ship. The report lists each target, entry, file count and expanded byte count. Save the finished file's SHA-256 digest and, for signed releases, publish the public signing key through a separate trusted channel.
3. Run a trusted copy on actual target systems. Verify first launch, assets, runtime libraries, full app behavior and data saves. Test offline if you promise offline use. Check Run and Install separately and verify that removal preserves user data.
4. For signed updates, test two successive versions with the same identity and source. Verify the default off setting and exercise both portable and installed copies. Follow the [update guide](updates.md).
5. Try a fresh account with the launcher that recipients will actually install. Check the double-click association and the first-run question. A test pass covers archive integrity and extraction. Desktop integration and runtime depend on the machine.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Missing or duplicate target | Use one record per target. Universal native packages need six. For one to five native builds, see [platform-specific releases](#platform-specific-releases). Web packages have one `web` record. Check target spelling before retesting. |
| Entry missing | Check the root and archive nesting. Confirm the entry exists inside that folder with the same case. For macOS, select the `.app` bundle and check `Contents/Info.plist` and its named executable. |
| PE, ELF or Mach-O architecture mismatch | Confirm the compiler's target or choose the correct archive. For a universal Mac bundle, check that its actual executable contains both required slices. Renaming a file does not change its architecture. |
| Unsafe name or link | Use clean release output with portable filenames. Preserve original signed Mac bundles and use their supported native packaging when they require links. |
| Output or recipe exists | Choose a new filename. Keep source folders, recipes, output and publisher keys separate. |
| File tests pass but the app will not open | Test the original build on the same OS, then test the package through ExeWiz from a fresh account. Check missing libraries, signing, display support, browser restrictions and ordinary OS trust prompts. Keep the security controls enabled. |
| Package test fails during staging | Check available temporary storage and that the package is a complete copy. Compare SHA-256 with the publisher's record. Use ExeWiz to rebuild the archive, then rerun `test`. |
| Double-click opens a different application | Open the file from ExeWiz or choose the correct app in your OS file association settings. See [onboarding](../README.md). |

## Platform-specific releases

Some desktop tools require a particular operating system. ExeWiz 0.5.0 adds `--platform-specific` for one to five native builds. Use a normal native recipe and include just the platforms you built. ExeWiz checks the current CPU and OS before it asks to run, and names the available builds when none match. It never substitutes another CPU, invokes an emulator or fetches a missing payload.

For example, put your Windows x64 application and its runtime files in `windows/` next to this `recipe.json`. Keep your output outside the input folder.

```json
{
  "id": "org.example.viewer",
  "name": "Viewer",
  "mode": "run",
  "version": "1.0.0",
  "sources": [
    { "target": "windows-x64", "root": "windows", "entry": "Viewer.exe" }
  ]
}
```

```sh
ewiz pack recipe.json -o Viewer.ewz --platform-specific --test
ewiz inspect Viewer.ewz
ewiz doctor Viewer.ewz
ewiz test Viewer.ewz --json
```

`--test` verifies each included build and extracts it to a temporary directory. Test the actual app on each supported system too. Doctor reports absent platforms as unsupported in the finished package. Source recipe checks and the graphical builder still assume universal coverage. Use the command above to build this format. Empty lists, duplicate or unknown targets, portable entries and mismatched executable headers are rejected.

Use `--sign` for releases you sign with your local publishing key. The signature covers the supported builds. Updates must retain all platforms that the installed version advertises. Adding the sixth native build lets you remove `--platform-specific` and publish the universal format. Formats 1–3 retain their existing coverage rules.

For a Wiz tool, choose the app file (for example `DiskWiz.ewz`) for local launch through ExeWiz. A filename ending in `-Setup.ewz` opens the online installer and needs access to release downloads. Verify the SHA-256 from the same release before opening either file. Offline apps may still need a network for their own features, such as sending an API request.
