# ExeWiz SDK v1

The SDK gives an app durable files and local services when ExeWiz launches it. Use it when your app needs a stable settings or save directory. Existing apps and packages can continue using their own storage and launch normally. The SDK needs no network service.

## Try the same app in eight languages

In a desktop source build, run `ewiz lab pack samples` in a folder without an existing `samples` directory. Run `ewiz lab check samples/Tally-rust.ewz` to test the Rust version and `ewiz lab open samples/Tally-rust.ewz` to use its window. The [Tally guide](../sdk/conformance/README.md) lists the toolchains and explains which versions still use language runtimes. Only exact built-in samples work in this experiment.

## Read the native launch context

Read **EXEWIZ_SDK_VERSION** at startup. Version **1** means the following variables are available to the native child process. An app launched outside ExeWiz can use its existing storage conventions when this variable is absent.

| Variable | Value |
|---|---|
| EXEWIZ_SDK_VERSION | The string **1**. This describes the SDK contract independently of the package version. |
| EXEWIZ_APP_ID | The stable ID from the package recipe. |
| EXEWIZ_APP_NAME | The package display name. |
| EXEWIZ_APP_VERSION | The semantic version of the approved package. |
| EXEWIZ_APP_MODE | **run** or **install**, from the recipe. |
| EXEWIZ_APP_TARGET | The build target ExeWiz selected, such as **windows-x64**. |
| EXEWIZ_APP_ROOT | The folder containing the selected executable or .app. Use it to locate bundled files and keep those files unchanged. For a Mac bundle, use the bundle's own APIs for resources inside it. |
| EXEWIZ_DATA_DIR | Files that should survive launches and package upgrades. |
| EXEWIZ_CONFIG_DIR | The app's settings. The SDK CLI uses **settings.json** here. Apps can keep their own configuration in another file. |
| EXEWIZ_SAVE_DIR | App save files. The SDK reserves filenames of the form **slot-SLOT.txt** for shared text saves. |
| EXEWIZ_CACHE_DIR | Rebuildable data. Keep documents and saved work elsewhere. |

Data, config, saves and cache are created under the current ExeWiz profile, using the application ID to derive the directory. Keep this ID stable across versions. A portable file and an installed copy with the same ID share these directories within the same profile. A profile override or different ID gives a separate set of directories. Removing a managed installation leaves SDK data in place. If you want to delete that data, back it up and remove only the app directories you identified through the launch context.

ExeWiz supplies the environment when it launches a native app. Other apps with a copied environment may claim the same variables. Treat the ID and paths as local metadata. Native apps run with the current account's permissions. SDK paths organize data by app and cannot isolate one native program from another. Web packages use normal browser storage and permissions. Portable WASI programs receive the metadata supplied by their restricted runtime. Portable Lua programs use the [save API below](#use-saves-in-portable-lua).

## Use local CLI services

Run these commands from the native app with the inherited SDK environment. Use the installed **ewiz** executable or its known absolute path. ExeWiz does not put a new command on the app's PATH.

~~~text
ewiz sdk info
ewiz sdk settings set volume 65
ewiz sdk settings get volume
ewiz sdk settings remove volume
ewiz sdk save write checkpoint
ewiz sdk save read checkpoint
~~~

- **info** returns a JSON object with the SDK fields present in the environment. The keys match the variable names above.
- **settings set** parses a JSON value. Use your shell's quoting rules for strings, objects and lists. The SDK limits the complete settings document to 64 KiB. **get** prints a JSON value or **null** for a missing key. **remove** clears the key. Use these commands for concurrent SDK edits to the shared settings file.
- **save write** takes UTF-8 bytes from standard input. Close the input stream when the write is complete. **save read** returns the saved bytes as UTF-8, without adding a newline. A missing slot returns a nonzero exit code.
- Settings keys and save slots use 1–64 lowercase letters, digits, hyphens or underscores. Start with a letter or digit. The SDK save operation accepts up to 1 MiB per slot and verifies the input before replacing an existing save. For large saves or binary data, use your own files under **EXEWIZ_DATA_DIR**.
- ExeWiz writes settings and save replacements atomically. A program writing the same file directly is responsible for equivalent atomic replacement and coordination if it expects other programs to read the file.

An app launched through the native SDK can ask the user to select a local file or directory, show an informational message or exchange clipboard text. Call these commands in response to a user action.

~~~text
ewiz sdk dialog open
ewiz sdk dialog save
ewiz sdk dialog folder
ewiz sdk message "The export is complete." --title "My App"
ewiz sdk clipboard read
ewiz sdk clipboard write
~~~

- File dialogs return a JSON path string or **null** when the user cancels. Selecting a path leaves its contents untouched. The calling app decides what to do with it.
- The message box waits for dismissal. Text is limited to 4,096 bytes and the title to 128 bytes.
- Clipboard read returns UTF-8 bytes without adding a newline. Clipboard write accepts UTF-8 text from standard input with a 1 MiB limit. Clipboard reads are also limited to 1 MiB of returned text. This updates the current desktop clipboard on a write. On Linux the backend uses X11 or XWayland. Clipboard text may disappear on exit if the desktop has no clipboard manager to take ownership. ExeWiz does not keep a service running. Use your app's native clipboard interface when the clipboard content needs to survive for the lifetime of your own program.
- These commands require the desktop build feature, the native SDK environment and a working graphical session. A terminal-only build reports that the feature is unavailable.

### Native language helpers

Copy the helper files into your project. They read the SDK environment and resolve a checked text save filename without adding an ExeWiz library dependency. For normal app files, resolve a path under the supplied directories using your language's path APIs. For shared save slots, use the helpers to read files or call the SDK save command when writing a checked replacement.

| Language | Helper | Example |
|---|---|---|
| C# | [ExeWizSdk.cs](../sdk/csharp/ExeWizSdk.cs) | Use **ExeWizSdk.Available**, then **ExeWizSdk.SavePath("checkpoint")**. |
| Rust | [exewiz_sdk.rs](../sdk/rust/exewiz_sdk.rs) | Include it as a module. Call **exewiz_sdk::save_path("checkpoint")?**. |
| C | [exewiz_sdk.h](../sdk/c/exewiz_sdk.h) | Use **ewiz_sdk_v1()** before reading paths with **ewiz_get**. **ewiz_save_path** writes a path into the caller's buffer. Windows uses wide strings, so open saved files using the platform's wide filesystem APIs. |
| C++ | [exewiz_sdk.hpp](../sdk/cpp/exewiz_sdk.hpp) | Keep the C header in the adjacent **c** directory. **exewiz::save_path("checkpoint")** returns a filesystem path. |
| Python | [exewiz_sdk.py](../sdk/python/exewiz_sdk.py) | Import the module and call **exewiz_sdk.save_path("checkpoint")**. |
| JavaScript | [exewiz-sdk.mjs](../sdk/js/exewiz-sdk.mjs) | Import **savePath** in Node or the main process of an Electron app. A web page has no Node launch environment. |
| Go | [exewizsdk.go](../sdk/go/exewizsdk.go) | Put the file in an **exewizsdk** package under your module. **exewizsdk.SavePath("checkpoint")** returns a path and an error. |
| Java | [ExeWizSdk.java](../sdk/java/ExeWizSdk.java) | Add the class to your project, then use **ExeWizSdk.savePath("checkpoint")**. Add your package declaration if your app uses one. |

For a managed .NET project, see [publish a .NET app](dotnet.md). For other native build recipes, see [create a package](packaging.md).

## Use saves in portable Lua

The restricted portable Lua runtime exposes an **ewiz** table. Use **ewiz.id**, **ewiz.name**, **ewiz.version** and **ewiz.target** to read metadata. **ewiz.read_save(slot)** returns the saved string or **nil**. **ewiz.write_save(slot, contents)** writes UTF-8 text and returns **true** on success. Invalid slots, oversized values and storage errors are reported as runtime errors. The same 1 MiB limit and slot conventions apply. Each launch has a total write budget of 4 MiB. Every write counts for at least 4 KiB of that budget. Lua receives no arbitrary filesystem APIs from this SDK.

Lua saves have a separate scope from native app storage. A signed Lua package keeps its saves across updates with the same app ID and publisher key. The save scope of an unsigned Lua package uses its exact package digest and app ID. An unsigned build with changed bytes starts with empty save slots.

Try the [Lua sample](../sdk/lua/main.lua) from a source checkout with the ExeWiz CLI available in the current folder. Choose a fresh output filename if it already exists.

~~~sh
./ewiz build sdk/lua/main.lua -o LuaSave.ewz --test
./ewiz run LuaSave.ewz
~~~

Approve the trusted example when prompted. On the first run it writes a save. Open the same file again to read that save. Use your own app ID for a different app. The package checks do not execute the script. See the [terminal guide](../TERMINAL.md) for running packages and the [architecture](../ARCHITECTURE.md) for the launcher and its data lifecycle.
