# ExeWiz terminal guide

Use **ewiz.exe** on Windows or **ewiz** on Linux and macOS. The same binary offers an interactive builder and commands for scripts. You can package a game without installing ExeWiz as your file handler. The short `.ewz` and original `.ewiz` extensions have the same contents.

The examples assume `ewiz` is on your PATH. Check with `ewiz --version`. In an extracted kit, use `./ewiz` or `.\ewiz.exe` in PowerShell. For commands that use `examples/`, work from the root of an ExeWiz source checkout and use the full path to the kit executable if needed.

## Run a native app in the foreground

Use `ewiz Tool.ewz -- --help` or `ewiz exec Tool.ewz -- --help`. Double-click the same file to open the desktop entry. ExeWiz 0.5.1 and older only have the `ewiz run` launch command.

The child inherits your working directory and standard streams. ExeWiz waits for it and returns its exit status. Arguments after `--` go directly to the program. A new or changed package needs approval at a terminal. To run a trusted package with redirected input, use `ewiz exec --yes Tool.ewz -- args`. Approval here lasts one run. This command uses the exact local version and leaves update and approval preferences alone.

For separate desktop and terminal programs, place an executable named `ewz-cli` (`ewz-cli.exe` on Windows) beside the desktop entry in each native build folder. On macOS place it alongside the `.app` bundle. ExeWiz verifies the whole tree before launch. Without a companion, Windows and Linux use the native entry itself. For Lua, WASI and web packages use `ewiz run`.

When packaging your own CLI, set its public name in the argument parser. Some programs derive usage instructions from the executable filename and display `ewz-cli` when packaged. The [command comparison](research/results/README.md#command-names-in-packaged-apps) checks both output streams and the exit code.

## Compile a trusted source package

The development build accepts one Rust, C, C++ or Go source file with `ewiz lab pack-source FILE App.ewz`. Use `ewiz lab compile-source App.ewz --sha256 DIGEST OUTPUT` to build a native program without launching it. Use `ewiz lab run-source App.ewz --sha256 DIGEST -- ARGS` to build and run it once. These commands require a local compiler and a reviewed package digest. Both compiler and app have your account permissions. See the [four-language example](research/native/sum/README.md) before use.

## Start a project

Use a project you trust. The commands below create a starter, inspect its inputs, run a local preview and create a distribution. Only the local preview runs the example.

```sh
ewiz new Counter --language lua
ewiz doctor Counter
ewiz dev Counter
ewiz build Counter -o Counter.ewz --test
```

| Command | Result |
|---|---|
| `ewiz new FOLDER --language KIND` | Creates an editable project in a new directory. Choose `web` (default), `lua`, `wasi`, `csharp`, `rust`, `go`, `cpp`, `python`, `java` or `node`. |
| `ewiz doctor [PROJECT] [--json]` | Reports missing inputs and known obstacles. A failure returns a nonzero exit code. Source-only projects can still need a native release build. See [Doctor](docs/doctor.md). |
| `ewiz dev [PROJECT]` | Builds and launches a local preview. It may invoke compilers and scripts. It does not publish an installer or waive the six-target release rule. |
| `ewiz stage [PROJECT] -o FOLDER [--target TARGET]` | Exports one build for [collection across machines](docs/distributed.md). |
| `ewiz build [PROJECT] -o FILE [--universal] [--install] [--sign] [--test]` | Detects a [supported project](docs/build.md) and runs the required tools, or combines existing outputs. Supports `--compression zipwiz`, `--id`, `--name` and `--version`. |
| `ewiz wasm SOURCE.wat -o FILE.wasm` | Assembles a [WASI command](docs/portable.md) without executing it. |
| `ewiz sdk --help` | Lists [host services](docs/sdk.md) available to native apps. The SDK is optional. |

With no project argument, Doctor, Dev, Stage and Build use the working directory. Start with `ewiz doctor` on unfamiliar input. Build systems can run arbitrary project code. Use `ewiz test` to validate an existing package without executing it.

## Try it with Orbit

Open a terminal in the source checkout containing `examples/Orbit`.

```sh
ewiz tui examples/Orbit
```

1. The builder fills in the name, version and HTML entry. Press **C** to check the folder. To make an installer, move to **Default action** and press **Enter** to switch from Run to Install.
2. Select **Output file**, press **Enter**, clear the field with **Ctrl+U**, type `MyOrbit.ewz` and press **Enter**. Keep the output outside the source folder.
3. Optionally select **ZipWiz compression** and press **Enter** or **Space**. Press **S** to save a JSON recipe. The compression choice stays local to this build. **B** builds the file and tests every payload. On the report, **T** repeats the test.
4. **R** asks to launch this exact version once. **I** asks to install a copy in your library and approve direct launch. **Y** confirms either action. **Enter**, **N** or **Esc** cancels. Only run or install software you trust.
5. Press **Esc** to return to the project and **Q** to exit. Open the finished file again with `ewiz tui MyOrbit.ewz`.

## Start with your own software

Run `ewiz` or `ewiz tui` for the start screen. Use the arrow keys and **Enter** or the numbered shortcuts. On Windows, double-clicking **ewiz.exe** also starts the terminal interface.

| Start | What it does |
|---|---|
| **1** Browser game or app | Select a folder containing a local HTML entry. The whole folder ships. |
| **2** Native application | Fill in each build folder and its relative entry. Windows, Linux and macOS must each have x64 and ARM64 builds. |
| **3** Open a recipe | Load a saved JSON project to change its version or prepare a repeat build. |
| **4** Test a package | Check an existing .ewz or .ewiz and show its contents without opening the app. |
| **5** Installed apps | Test a copy from this account's library and optionally launch it. |
| **6** Lua | Create a portable Lua command with a UTF-8 entry. |
| **7** WASI | Choose a compiled WebAssembly command for the built-in runtime. |
| **8** Compatibility Doctor | Inspect a project, recipe or package. In an open draft, use **D** to diagnose the current edits. |
| **D** Resume draft | Return to your most recent project during this session. Opening a new project replaces the draft. |

Use **F2** in a source folder, recipe or package prompt to browse. Open a directory with **Enter**, then select **Use this folder**. **Backspace** goes up a directory. You can paste paths with spaces directly. In the editor, **Home**, **End**, arrows, **Delete** and **Ctrl+U** work on the field. **Tab** and **Shift+Tab** move between rows outside the editor. **Page Up** and **Page Down** scroll long reports. Use a terminal at least 52 columns by 15 rows, ideally 90 by 24.

**Before building**, keep credentials, signing seeds and personal files out of the selected directories. Use a stable app ID for releases. A saved recipe records the app details, input paths and optional update address. Paths outside the recipe directory may be absolute. Review them before sharing a recipe. The output path and optional signing switch are local build choices. An update address always requires signing.

## Use it in scripts

Run one command per step, or add `--test` to `quick` or `pack` to test the newly created file. Use a fresh output name each time.

```sh
ewiz quick examples/Orbit -o Game.ewz --test
ewiz quick examples/Orbit --install -o Setup.ewz --test
ewiz check examples/orbit.json
ewiz pack examples/orbit.json -o Release.ewz --test
ewiz inspect Release.ewz
ewiz test Release.ewz --json
```

To configure native builds, use `ewiz init native.json --native`, then `ewiz tui native.json` or edit the JSON in a text editor. See the [six-build sample](examples/zipwiz.json). Opening a folder directly in the terminal builder means a browser app.

| Command | What it checks |
|---|---|
| `check recipe.json` | Validates metadata, targets, source paths and entry points before packaging. |
| `inspect MyApp.ewz` | Reads the archive and verifies metadata, payload hashes and any signature. Prints JSON. |
| `test MyApp.ewz` | Also extracts every target into private temporary storage, verifies the result against the manifest and cleans it up. |
| `run MyApp.ewz` | Actually opens the current machine's payload after approval. Honors existing update settings. |

**For automated builds** use `test --json` and check its exit status. A successful test returns zero and prints `ok: true`, `executed: false`, verified metadata in `report.info` and an array in `report.results`. Each result includes the target, relative entry, file count and expanded bytes. Verification failures return a nonzero status with `ok: false` and an error. A redirected `ewiz` with no arguments prints help. Explicit `tui` requires a terminal and fails promptly if input or output is redirected.

Testing does not run code, install anything, check for updates or save trust. It needs enough temporary space for the largest target. A pass cannot guarantee graphics, browser behavior or system dependencies. Test on actual machines before distributing. Unlike normal launches, an approved **R** from a report runs the exact tested version without fetching updates or changing existing preferences.

## Manage installations and updates

```sh
ewiz install Release.ewz
ewiz list
ewiz run org.exewiz.orbit
ewiz remove org.exewiz.orbit
```

Use the following commands on a package with a **signed update source**. Orbit ships unsigned, so the update commands below use an example name.

```sh
ewiz updates MyApp.ewz on
ewiz update MyApp.ewz
ewiz updates MyApp.ewz off
ewiz forget MyApp.ewz
```

Use the installed ID in place of the path to configure that copy independently. See the [publishing guide](README.md#optional-updates) for signing and update hosting. Run `ewiz --help` or `ewiz quick --help` for all options.

## Command reference

The syntax below uses `ewiz` for the executable. If the kit is outside your command search path, prefix it with `./` or use the full executable path. Brackets indicate optional arguments. Quote a path with spaces. Use `ewiz COMMAND --help` for a specific command.

### Create and inspect

| Syntax | Result |
|---|---|
| `ewiz` | Starts the interactive builder when both input and output are terminals. Otherwise prints help. |
| `ewiz tui [INPUT]` | Opens the start menu, a web folder, a `.json` recipe or a finished package. Passing a package starts a verification report. |
| `ewiz init [RECIPE] [--native]` | Creates a new template. The default name is `recipe.json`. The native template has six rows. Edit placeholder paths before building. |
| `ewiz quick FOLDER -o FILE [OPTIONS]` | Packages a local browser folder. See the options below. |
| `ewiz check RECIPE` | Checks input directories, metadata, portable paths and target coverage. Writes no archive. |
| `ewiz pack RECIPE -o FILE [OPTIONS]` | Builds from a saved recipe. It verifies the archive before publishing it to the requested filename. |
| `ewiz dotnet PROJECT -o FOLDER [OPTIONS]` | Runs the .NET SDK for six targets and writes a recipe to a new folder. Use a trusted project. See the [C# guide](docs/dotnet.md) for `--assembly`, `--version`, `--id` and `--install`. |
| `ewiz inspect FILE` | Prints verified metadata as JSON, including the complete archive digest. |
| `ewiz test FILE [--json]` | Verifies the package and stages every target temporarily. Prints a human-readable report by default. |

`quick` accepts the following options. `pack` reads the equivalents from the [recipe](docs/packaging.md#recipe-reference) except for the four shared build switches.

| Option | Default and behavior |
|---|---|
| `-o FILE` or `--output FILE` | Required by `quick` and `pack`. Use a new `.ewz` or `.ewiz` file outside every source folder. The parent directory must exist. |
| `--name NAME` | Uses the folder name when omitted. |
| `--id ID` | Otherwise uses `local.` plus the lowercase ASCII letters and digits from the name, up to 94 characters. Falls back to `local.game` when empty. Set an explicit stable ID when sharing. |
| `--version VERSION` | The **package** version defaults to `1.0.0`. Use `ewiz --version` at the top level to print the **tool** version. |
| `--entry PATH` | Defaults to `index.html`. A relative path inside the build folder can select a different HTML file. |
| `--install` | Makes Install the first action. Leaving it out gives Play priority. |
| `--update SOURCE` | Adds a stable HTTPS address or an absolute local package path and signs the result. Creating the package does not publish it. |
| `--sign` | Available to `quick` and `pack`. Signs with this profile's key even without a configured update address. |
| `--compression standard` or `--compression zipwiz` | Both commands default to standard. [ZipWiz](docs/compression.md) tries a smaller build and reports the result. Both can require ExeWiz 0.4 when using format 3. |
| `--test` | Available to `quick` and `pack`. Performs the extraction test after writing the package. A post-build failure can leave a file on disk. Check the command's status before sharing it. |

### Run, manage and update

`COPY` is either a file path or a managed application ID. Use a path for the portable file and the ID returned by `list` for the installed copy. If the same name also identifies a file, the file wins. IDs ending in `.ewz` or `.ewiz` are interpreted as package paths by the resolver. Choose an unambiguous ID.

| Syntax | Result |
|---|---|
| `ewiz run COPY [--remember] [--updates] [--yes]` | Requests a launch. `--remember` saves direct-launch permission. `--updates` enables signed checks on opening. Existing preferences still apply when flags are omitted. |
| `ewiz install FILE [--updates] [--yes]` | Installs a verified managed copy and authorizes direct launch for it. Automatic checks start off unless requested. |
| `ewiz list` | Prints a JSON array with `info`, `path`, `approved`, `installed` and `updates` for each healthy managed copy. Warnings about damaged files go to standard error. |
| `ewiz list --inventory` | Shows the name, version and path with the package metadata for each installed app. This display list omits launch approval and update permissions. A failed check stops the scan. Use the regular list for a full review. |
| `ewiz update COPY` | Checks and applies a signed replacement once. It can change the selected file. |
| `ewiz updates COPY on` or `ewiz updates COPY off` | Changes the automatic preference for that copy. The source must support signed updates to enable it. |
| `ewiz forget COPY` | Clears direct-launch permission and automatic update checks. |
| `ewiz remove ID [--yes]` | Removes the installed copy by ID. The original source package remains. |

`--yes` skips the terminal's approval prompt for the requested action. It is suitable only when the caller has already made that decision for an identified, trusted file or installation. It never bypasses package verification. With no affirmative answer or existing approval, a command that needs confirmation fails instead of granting permission. Inspection and testing need no approval flag.

## Automate a package test

Use the exit code to stop a failed release. On success, check the reported app ID and version against the intended release as well. These examples test an `Orbit.ewz` built from this repository with `ewiz pack examples/orbit.json -o Orbit.ewz`, without launching or installing it.

### PowerShell

```powershell
$raw = & ewiz.exe test .\Orbit.ewz --json
if ($LASTEXITCODE -ne 0) { throw ($raw -join [Environment]::NewLine) }
$result = ($raw -join [Environment]::NewLine) | ConvertFrom-Json
if (-not $result.ok -or $result.executed -or
    $result.report.info.id -ne 'org.exewiz.orbit' -or
    $result.report.info.version -ne '1.0.0') { throw 'Unexpected release' }
$result.report.results | Format-Table target, entry, files, bytes
```

### Bash or Zsh

The following example uses Python 3 to read the JSON. ExeWiz itself has no Python runtime dependency.

```sh
(
  set -eu
  report=$(ewiz test ./Orbit.ewz --json)
  printf '%s\n' "$report" | python3 -c '
import json, sys
r = json.load(sys.stdin)
app = r["report"]["info"]
if not r["ok"] or r["executed"] or (app["id"], app["version"]) != ("org.exewiz.orbit", "1.0.0"):
    raise SystemExit("Unexpected release")
for build in r["report"]["results"]:
    print(build["target"], build["entry"], build["files"], build["bytes"])
'
)
```

For the included sample, expect one `web` entry named `index.html`. A native release must include all six targets. `files` counts regular files and `bytes` measures the expanded payload. The digest covers the entire package file. For a signed release, independently check the expected public key. An ID and version alone are easy to imitate.

If the command reaches package verification and fails, `test --json` emits `ok` set to false, `executed` set to false and an `error` string. Invalid command syntax can fail before a JSON report exists. Handle that case through the process status and standard error. The `quick` and `pack` output is human-readable even with `--test`. Invoke `test --json` separately when a pipeline needs JSON.

## Profiles for testing

Set `EXEWIZ_HOME` to a new absolute directory to isolate test keys, receipts, caches and library operations. Keep it outside all source trees. Restore or unset the variable before using your real profile. Live file associations are disabled in this mode. This setting changes ExeWiz storage only. It does not sandbox an app you launch.

The [signed update rehearsal](docs/updates.md#run-a-local-update-rehearsal) sets up a temporary profile, builds two versions, changes preferences and updates both copies. For failures, see [troubleshooting](docs/troubleshooting.md).

[Back to the README](README.md) · [Technical reference](ARCHITECTURE.md)
