# Compatibility doctor

Doctor checks how far a file or project has progressed toward an ExeWiz release. It reads files and verifies entries without running the app, invoking build tools, installing software or contacting an update source.

## Open Doctor

- **Desktop**. Select **Doctor**, then choose a folder or file. In **Pack**, **Diagnose draft** checks the current inputs. Return to the form with **Pack**.
- **Terminal builder**. Choose **8 Compatibility doctor**. Type a path or press **F2** to browse. In a draft, press **D** to diagnose the current inputs. Use the arrow keys to scroll through findings and **Esc** to return.
- **Command line**. Use `ewiz doctor PATH` for text or `ewiz doctor PATH --json` for machine-readable findings.

Doctor recognizes packages, JSON recipes, native export folders with `<target>.entry` files, and common project or entry files. For source projects it suggests ways to produce release outputs. A single native binary cannot provide all six native builds.

For recognized projects, Doctor samples up to 32 source and .NET project files at the root and in conventional source folders. It checks the first 128 KiB of each. It flags declared Windows target frameworks, WPF and Windows Forms settings in .NET projects. Registry API references and drive-letter paths are hints that may be guarded by platform checks. Doctor does not evaluate build conditions or resolve the project's dependencies.

## Read the report

| Result | Meaning |
|---|---|
| Validated | The entry or package passed ExeWiz's static input checks for that target. |
| Declared | A file or recipe declares a candidate. Its full release inputs still need verification. |
| Missing | A native build was absent. |
| Unverified | No package or release recipe was available to verify that target. |

Use the **requires ExeWiz** line from a packaged file or build report to tell recipients which launcher they need. The actual archive can set a different minimum from the defaults for your input type.

A passing Doctor report covers only the static checks described in its findings. Run the program on each intended OS and architecture before sharing. Check dependency versions, permissions and native signing on clean test systems. To exercise package extraction without running code, use `ewiz test FILE.ewz`.

## Portable Lua and WASI

In the desktop Pack screen, choose **Lua script** or **WASI program**. In the terminal builder, choose **6** or **7**. Select a clean folder and set the relative entry for that type. The default entries are `main.lua` and `main.wasm`.

Lua packages use a nonempty UTF-8 Lua script. WASI packages use a compiled WebAssembly v1 WASI Preview 1 command module. When checking source files or a draft, Doctor validates Lua syntax and the WASI module's entry point and imported function signatures without starting the program. Opening an existing package in Doctor checks archive integrity. Use the full package test to also validate the portable entry after extraction. Program output appears in the launcher after a run.
