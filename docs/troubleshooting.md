# Troubleshooting and recovery

Start with the exact file that failed. If the file came from someone else, verify its source before approving a launch. Keep the original file, any saves and the error message until you know which copy is affected.

## The launcher reports an unknown codec

Check `ewiz --version`. Older clients can report an unknown `codec` or `storage` field when handed a new manifest. Upgrade to the version shown in the build report. Standard compression alone cannot remove format 3 features such as shared assets. Keep your working copy until the new package verifies. See [format versions](storage.md#format-versions).

## Find the failing step

From a terminal in your extracted kit, substitute the actual filename. Quote paths containing spaces. Each of these checks leaves the application closed.

```sh
./ewiz --version
./ewiz inspect "My Game.ewz"
./ewiz test "My Game.ewz" --json
./ewiz list
```

| Observation | Next step |
|---|---|
| The tool itself cannot start | Confirm you extracted the archive and chose the launcher built for this OS and CPU. Check the [platform notes](../packaging/README.md). |
| `inspect` fails | Start with the archive or publisher. Compare its digest with an independently obtained value. Ask for a fresh file if it is incomplete. |
| `inspect` passes but `test` fails | Read the target and staging error. Check available temporary space and permissions. ExeWiz stages one full target at a time. |
| Both pass but double-click fails | Use **Open package** directly. If it opens, focus on the file association. |
| Testing succeeds but the app fails after approval | Check its native dependencies or browser requirements. Try the original trusted build outside the package on the same OS. |
| The library shows a different version | The portable file and managed copy have separate paths and settings. Compare the ID, version and digest from `inspect` and `list`. |

## Opening and file associations

### The desktop does not recognize the extension

1. Confirm the full filename ends in `.ewz` or `.ewiz`. A file with an extra `.zip` extension may still be a distribution archive. Extract the kit before opening a package.
2. Open **ExeWiz** or **ExeWiz.exe** with no file for the package tools. The shorter **ewiz** or **ewiz.exe** starts the terminal tools.
3. Choose **Open package** and open the file directly. If verification fails, fix the file before changing associations.
4. Choose **Settings → Enable double-click** in the current ExeWiz. Existing defaults can remain in place. Use the OS's **Open With** control to select ExeWiz for each extension as needed.

| Platform | Check |
|---|---|
| Windows | Run the GUI under your normal account. Close other copies before updating the registered launcher. A managed desktop may control default apps. Use a storage volume that can preserve Windows download security metadata. |
| Linux | Use a graphical session with a working default browser, `xdg-utils` and `shared-mime-info`. Desktop menus may need a refresh after registration. |
| macOS | Open the assembled `ExeWiz.app`, then enable integration. The standalone Rust GUI does not include the Finder event bridge. Check the [Mac test plan](macos-testing.md). |

`EXEWIZ_HOME` is a testing override. With it set, ExeWiz prevents live file association registration. Use a normal desktop session without that override to register for your account. **Remove association** leaves the library and launcher files used by shortcuts in place.

### It asks for permission every time

Answer **Yes** to the first-run question; ExeWiz remembers it for that exact file. It asks again if the file was moved, renamed or replaced. For a managed installation, use **Library → Manage → Run directly from my library and shortcut**. Opening through **Open package** in the ExeWiz window deliberately takes you to the review screen instead of running.

The file path and digest must match the saved receipt. A moved or changed file can require new consent. To revoke consent and automatic checks for one copy, use `./ewiz forget "My Game.ewz"` or pass the installed application ID. The file remains available.

### Installation reports a missing shortcut

Read the whole message. The package can already be installed even if the shortcut failed. Confirm with `./ewiz list`, then open it from **Library**. Enabling double-click from the GUI attempts to create menu entries for existing installations too. In an isolated test profile a missing desktop shortcut is expected.

## Game or app behavior

### The browser opens a blank page

- Open the original local HTML export directly in the same browser. Check the developer console for missing files, module restrictions or requests that need HTTP.
- Use paths relative to the HTML entry. Match the exact case of folders and filenames, even on a case-insensitive development machine.
- If the game requires a service or remote API, packaging it does not supply that service. Test the exported game with the network disconnected before promising offline play.
- If HTML opens in an editor, check the operating system's default application for local HTML files. The launcher delegates browser content to that handler.

### A native target passes tests but exits

The test checks the entry and archive. It cannot verify external libraries, platform policies, graphics drivers, specific OS versions or every processor feature. Confirm that the launcher was built for the intended CPU. Compare the unpackaged program and the staged release folder with the same account. Preserve the platform's security prompts and logs. A missing dependency should be resolved through the app vendor or the OS package manager.

For Mac framework links, case collisions, wrong bundle entries and wrong CPU headers, see the [packaging reference](packaging.md). Changing an extension does not convert an executable.

## Storage and saves

Use the [profile location for your system](../README.md#storage-and-recovery). In a test session, `EXEWIZ_HOME` replaces the profile root and must be absolute. Keep test profiles separate from normal library data.

| Item | Purpose | Recovery advice |
|---|---|---|
| `apps/` | Managed packages indexed by a hash of the app ID | Use `list` to identify paths. Remove healthy copies through **Manage**. Do not edit archive contents. |
| `receipts/` | Per-copy digest, launch approval and update choice | Use **Save preferences** or `forget`. A damaged receipt can require fresh consent. |
| `runtime/` | Verified working files for portable and installed apps | Close the app first. Back up app-created files before moving anything. |
| `saved/` | Older working trees preserved when the current tree no longer matches | Look inside the preserved `app` directory for saves. Import personal data using the app's documented method. Avoid copying executables over verified files. |
| `launcher/` | Registered GUI copy on Windows and Linux | Use the current desktop launcher to repair registration. macOS uses the account's Applications folder. |
| `publisher.ewiz-key` | Raw private signing material for this publishing profile | Keep a private backup. Never attach it to bug reports, packages or public repositories. |
| `manager.lock` | Coordination among active operations | Let the current operation finish. Do not delete the lock file to force concurrent changes. |

### A save seems to have disappeared

First determine which copy you played. The original, an installed copy and a renamed file can have different runtime paths. Browser storage may also differ by profile and file location. Check the app's normal user-data folder, exported saves and the original browser profile. If the game wrote beside its executable, look under `saved` and any retained `runtime` directory. Keep a backup before using the game's own restore or import command. ExeWiz never automatically merges changed files back into a fresh release.

### One damaged installation remains in the library folder

Healthy apps can still appear in `list` while the terminal reports the damaged path on standard error. Close all instances. Confirm the exact affected path in the message. Preserve your user data and move only that damaged archive to a separate backup location before installing a verified replacement. If an old menu entry remains, refresh integration after reinstalling. Never clear the entire profile to repair a single app.

## Updates

| Message or symptom | What to do |
|---|---|
| No update controls | The file needs both a signature and an update source. A signed offline package can have no update channel. |
| Update unavailable or cannot write next to the file | Check connectivity, free space and write permissions. A read-only file can be copied to a writable folder and reviewed again. |
| Publisher key differs or app identity changed | Stop and confirm the release through an independent publisher channel. A key change cannot continue the original update relationship. |
| Same or older version rejected | Changed bytes require a new version with higher precedence. Build metadata alone cannot advance it. |
| Package changed after review | Reopen and check the new version and digest. ExeWiz refused to act on an outdated review. |
| Another operation is in progress | ExeWiz waited a minute for another build, update or installation. Let it finish, then retry. |

The [update guide](updates.md) includes a local rehearsal, key recovery limits and a deliberate rollback process.

## Report a reproducible problem

Include the ExeWiz version, OS and CPU, exact action, whether a portable or managed copy was used, and the complete error with personal details removed. Say whether `inspect` and `test` passed and which target failed. For an issue with packaging, a minimal sample using generated data and a redacted recipe is more useful than a full application.

Review all logs before sharing. Reports can include local paths, private update addresses, app IDs and signing metadata. Never include the publisher key file, tokens, private URLs, unrelated user files or the entire profile.

[Back to the README](../README.md) · [Terminal commands](../TERMINAL.md) · [Package internals](../ARCHITECTURE.md)
