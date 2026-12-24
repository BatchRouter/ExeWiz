# Test ExeWiz on macOS

You can get useful Mac test results from a Windows or Linux computer. Use the local package checker first. Then run the included workflow on hosted Macs. Reserve a short interactive Mac session for Finder, desktop prompts and the actual application.

**Evidence from 0.4.0** — The Windows and Ubuntu CLIs produced identical reports for a six-build ZipWiz package containing 110 files. Both Mac entries were staged. The 0.2 Mac platform module was type-checked separately for both CPU targets. Recheck the full 0.4 launcher and compression dependencies on native hosts. The workflow and shell scripts were checked locally. At that release, a complete native Mac build, Finder launch and signed distribution test were still outstanding.

## What each check can prove

| Where | Evidence | Still needs a separate check |
|---|---|---|
| Windows or Linux | The package passes integrity checks, both Mac bundles declare an executable and its Mach-O architecture matches. Every target can be extracted on the test host. | Loading macOS frameworks, code signing policy, real launches and user interaction |
| GitHub-hosted Intel Mac | The planned job builds the x64 launcher and CLI, compiles the Finder bridge, tests the Rust code, checks the packaged app and exercises CLI installation. | Finder behavior and the app's own native features |
| GitHub-hosted Apple silicon Mac | The same planned checks run as native ARM64 processes. | Intel behavior, older macOS releases and physical device features |
| Interactive Mac | Double-click, file type ownership, prompts, browser handoff, shortcuts, upgrades and app behavior on that account | Other OS versions, CPU types and user setups |

A hosted test of **ExeWiz** checks the launcher and its samples. For software you package yourself, add a separate runtime test for **your app** on each target.

## First check from Windows or Linux

If you have a native package, run the commands below from a kit folder. Replace `MyApp.ewz` with its path.

```sh
./ewiz inspect MyApp.ewz
./ewiz test MyApp.ewz --json
```

For a native build, find `macos-x64` and `macos-arm64` in `report.results`. Confirm each entry points to the intended `.app`. Inspect the other four targets as well. A browser package such as Orbit has a single `web` result and opens using the local HTML handler. These commands do not execute the app.

If a Mac target fails, check the bundle's parent directory, `Contents/Info.plist` and the executable named by `CFBundleExecutable`. A universal binary can cover both Mac targets. A single-architecture binary cannot. Many Mac frameworks use symlinks, which this format rejects. See [native packaging](packaging.md#package-native-builds).

## Run the two hosted Mac jobs

The source includes `.github/workflows/macos.yml`. It is manual-only. A local Git checkout has no hosted runner by itself. GitHub needs the workflow on the repository's default branch, Actions enabled and a person with permission to dispatch it. See [GitHub's manual workflow instructions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

1. Use a reviewed copy of this project in an authorized GitHub repository. Check the repository's Actions policy and usage allowance before running. A private repository can consume included minutes or incur charges.
2. Open **Actions → Test ExeWiz on macOS → Run workflow**. Choose the revision to test. Record the commit SHA shown on the run so you can match evidence to source.
3. Watch both jobs. The workflow requests `macos-26` for Apple silicon and `macos-26-intel` for Intel. Verify the labels against [GitHub's runner inventory](https://docs.github.com/en/actions/reference/runners/github-hosted-runners) if a job stays queued.
4. Open each job's environment, build and verification steps. Confirm the native processor, OS version, Swift toolchain and Rust target. A failed job leaves the other job running so you can compare results.
5. On success, download the corresponding `ExeWiz-macos-arm64-…` or `ExeWiz-macos-x64-…` artifact from the run summary. The final suffix is the run attempt number. Each artifact contains one compressed kit and `SHA256SUMS`. The workflow requests seven days of retention. Archive evidence promptly if you need it longer.

The workflow uses a read-only repository token for checkout, installs stable Rust and downloads locked dependencies. It does not publish releases, access a Developer ID signing key or submit anything to Apple. A successful job produces an **ad-hoc signed development build**. A downloaded development build can still be blocked by macOS security policy.

### What the workflow runs

The job checks `uname -m`, runs `bash packaging/preview.sh`, then calls `packaging/macos/smoke.sh` on the generated kit. The build script compiles both Rust executables, runs the release tests, compiles the Swift opener, and constructs and signs `ExeWiz.app`. The kit ships no sample packages; the smoke script uses the kit's `ewiz` to build both Orbit packages, the Lua counter and the WebAssembly greeting from this checkout's `examples/`.

The smoke script is for a trusted, locally built kit. It unpacks that archive and executes the included command-line tool. Do not feed it an untrusted archive.

- Checks the host and expected CPU. It rejects a translated session and expects a thin preview kit built for that processor.
- Checks execute permissions and Mach-O architecture for `ewiz`, the Rust desktop binary and the Swift bridge.
- Validates the bundle identifier, entry, document type, both filename extensions, signature and version agreement.
- Tests Orbit under `.ewz` and `.ewiz` and compares the JSON reports. Tests the installer separately.
- Runs the Lua counter twice in the isolated profile to verify that the count persists, then checks the WASI greeting output.
- Installs the sample into a temporary `EXEWIZ_HOME`, lists it, compares the managed copy with the original, removes it and verifies that the original survives. It leaves the GUI closed and avoids changing Finder associations.

## Repeat the checks on a Mac

Use a native terminal on a Mac with Apple's Command Line Tools, stable Rust and Git. The bridge targets macOS 13 or later. Start at the root of the source tree. The following example uses the 0.5.0 filenames.

```sh
bash packaging/preview.sh
```

Run **one** of these lines to match the CPU reported by `uname -m`.

```sh
bash packaging/macos/smoke.sh dist/ExeWiz-0.5.2-macos-arm64.tar.gz arm64
bash packaging/macos/smoke.sh dist/ExeWiz-0.5.2-macos-x64.tar.gz x86_64
```

If the build script reports an existing archive, move that archive to your evidence folder first. Never overwrite the previous test evidence by accident. For a hosted artifact, unpack the GitHub download, open the directory containing `SHA256SUMS` and run `shasum -a 256 -c SHA256SUMS`. This detects a mismatched archive. Confirm the originating repository, workflow run and commit separately.

## Check Finder and a real app

Interactive Finder review is pending for both preview kits. Use a fresh test account on each CPU family to complete it. Keep normal macOS trust controls enabled. The automated test uses an isolated profile. Start a separate interactive session without `EXEWIZ_HOME` for registration. Use a local development build or a properly signed and notarized candidate suitable for the test.

| Step | Expected result |
|---|---|
| Build `Orbit.ewz` with `./ewiz pack examples/orbit.json -o Orbit.ewz` in this checkout. Open `ExeWiz.app` from the extracted kit, choose **Open package** and open it. | The review shows Orbit, the selected browser target and the unsigned status. Nothing plays before approval. |
| Choose **Play** and switch tracks in Orbit. | The browser opens the game, controls work and the source package stays intact. |
| Choose **Enable double-click**. Check **Open With** for both extensions. | A per-user copy appears under `~/Applications`. Finder can route both types to ExeWiz. Record any default-app prompt. |
| Quit the launcher. Double-click a fresh `.ewz` file. Repeat with a copy named `Orbit legacy.ewiz` and with a launcher window already open. | Each open request reaches the correct package once, including a path with spaces. The new path requests review. |
| Enable **Remember permission for this package**, launch and reopen it. Replace the test copy with a different valid package. | The unchanged file can launch directly. The replaced file needs review. |
| Build `Orbit-Setup.ewz` with `./ewiz quick examples/Orbit --install -o Orbit-Setup.ewz`. Install it and reopen it from the library and `~/Applications/ExeWiz Apps`. Remove it from the library. | Both entry points launch the managed copy. Removal clears the managed package and its shortcut while retaining the original installer. |
| Test a trusted native package containing an app you control. | The correct architecture starts. Check its resources, save location, network needs, restart and uninstall. |
| Rehearse a signed update and an unavailable update source. | The correct version is selected and an unavailable update leaves a usable local copy. Follow the [update walkthrough](updates.md). |
| Choose **Remove association**. | Record what Finder offers next. Finder may rediscover a bundle still present in Applications. Check that the library was preserved. |

A returning 0.1.0 user should also enable double-click from the new launcher and check both extensions, existing shortcuts, settings and previously installed apps. If an upgrade fails, record the exact message and preserve any recovery path shown.

## Public delivery is a separate check

The `.ewz` publisher signature protects the package and its update relationship. The macOS application has its own signing requirements. A locally valid ad-hoc signature is insufficient evidence of public distribution readiness. For a public build, follow [Apple's notarization guidance](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) and [Apple's explanation of downloaded app checks](https://support.apple.com/en-us/102445). Test the final downloadable artifact on a clean account with Gatekeeper enabled, including the offline case. Record blocked launches as failures. Do not strip quarantine metadata or disable Gatekeeper.

## Record the result

Copy this template into your release notes for each machine. Mark any item you could not exercise as **untested**.

```text
Commit and workflow URL
Kit filename and SHA-256
macOS version and build
Native CPU and Rust host
Build and Rust tests
Bundle and CLI smoke test
Finder cold and warm opens for both extensions
Portable play, install, shortcuts and removal
Native payload, data persistence and updates
Downloaded build and trust prompts
Failures, reproduction steps and owner
```

[Back to the README](../README.md) · [Platform packaging](../packaging/README.md) · [Troubleshooting](troubleshooting.md)
