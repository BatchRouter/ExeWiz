# Build a universal package

Use `ewiz build` when you have app source, a recipe or a collection of platform exports. A release always contains every required target. It can use one portable entry or six real native builds. ExeWiz never fills missing targets with another platform's executable.

Run `./ewiz` or `.\ewiz.exe` if you are using a local tool outside your command search path.

Build tools can run project scripts, compiler plug-ins and hooks, and may restore dependencies. Only build projects you trust. `ewiz inspect`, `ewiz test` and opening finished packages do not run build tools.

## Start with a project or a file

```sh
ewiz build examples/Orbit -o MyOrbit.ewz --test
ewiz build examples/portable/Counter/main.lua -o MyLuaCounter.ewz --test
ewiz build examples/portable/Greeting/main.wat -o MyWasiGreeting.ewz --test
ewiz build examples/orbit.json -o MyOrbit-Setup.ewz --install --test
```

A directory containing a clean `index.html` web export can contain relative assets. Passing a single `.html`, `.lua` or `.wasm` file stages only that file. An explicit `.wat` file is assembled into a `.wasm` entry before packaging. For a portable entry that needs other local files, use a recipe to name the clean source folder and entry. A Wasm entry must be a core WASI-compatible module for the runtime, rather than a browser-only Wasm export. Package checks verify the archive and stage the declared payloads. Runtime behavior still needs a local run.

The current directory is the default project. A folder with `recipe.json` uses that recipe. If there are multiple supported native manifests in the same folder, pass the intended manifest explicitly. A package output path must be new and outside every source folder. The default name uses the package name and version. If you are inside a payload folder, ExeWiz moves the default output to its parent.

```sh
ewiz build PROJECT -o App.ewz --universal --name "My App" \
  --id org.example.myapp --version 1.0.0 --install --sign --test
```

`--universal` makes the already-required coverage explicit. In a recipe, `--name`, `--id` and `--version` override metadata, and `--install` selects the managed-install default. For source or staged exports the default app ID uses `local.` and the inferred name, and the version defaults to `1.0.0`. Choose a stable app ID for distributions. `--compression zipwiz` tries the optional compressor and keeps the smaller archive. A compressed package needs a launcher with ZipWiz compression support.

## Build and stage native software

Choose an executable project and put your usual compiler tools on the command search path. ExeWiz does not install compilers, SDKs or global build dependencies for you. Set up any project-specific workload, target runtime, linker or application framework before building. Use your existing release pipeline when you need custom arguments, signing, native libraries or application-specific asset handling.

| Source | What the adapter does | Typical limit |
|---|---|---|
| .NET `.csproj` | Publishes self-contained app hosts for the six RIDs. Native Mac targets get preview app bundles. | The framework and native dependencies must support every RID. Use the existing `ewiz dotnet` command to specify an assembly name different from the project filename. [C# walkthrough](dotnet.md) |
| Rust `Cargo.toml` | Builds one release executable per Rust target and uses Cargo's reported binary path. | Required Rust targets and linkers must already exist. For multiple executables, assets or dynamic dependencies, prepare explicit exports. [Cargo build documentation](https://doc.rust-lang.org/cargo/commands/cargo-build.html) |
| Go `go.mod` | Builds the root main package with `GOOS` and `GOARCH` for the target. | The automatic adapter disables cgo. Projects that need cgo, sidecar assets or a main package in another directory can supply their own exports. [Go command reference](https://pkg.go.dev/cmd/go) |
| C/C++ `CMakeLists.txt` | On the target host, configures, builds and installs into a private directory. | Define CMake install rules. Include one executable at the root or under `bin`, or one Mac `.app`. To select a different path, add `ewiz-TARGET.entry` to the CMake project root. [CMake command reference](https://cmake.org/cmake/help/latest/manual/cmake.1.html) |
| Node `package.json` | Runs the project's npm `build` script, then packages `dist/index.html` and its static assets under the web target. | Install project dependencies first. The web export needs local-file-compatible asset paths. Electron apps, server-only Node apps and other export layouts need your own release process. [npm scripts](https://docs.npmjs.com/cli/using-npm/scripts) |
| Python `main.py`, `pyproject.toml` or an explicit `.py` file | Uses PyInstaller from the active Python environment to build a single-file executable on the target host. On the Mac it wraps the result as an app. | Projects using custom spec files, dynamic imports, a GUI or external data may need their own PyInstaller export. [PyInstaller usage](https://pyinstaller.org/en/stable/usage.html) |
| Java `pom.xml`, `build.gradle`, `build.gradle.kts` or a runnable `.jar` | Uses Maven or Gradle when building a project, then runs the target host JDK's `jpackage` to stage an app image. | Use one runnable JAR that includes its dependencies. If the image uses symbolic links or custom runtime files that do not fit the format, prepare a supported export yourself. [Oracle's jpackage reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html) |

.NET, Cargo and Go can attempt all six directly with `ewiz build`. If a target is missing or fails, no native package is created. For host-specific toolchains use `ewiz stage` on each supported OS and architecture. The compiler and its toolchain control which hosts can build which targets. A successful cross-build does not show that the result works on the target system.

## Combine outputs from several machines

Run this on each matching native test or build machine. The `--target` argument is optional when using the host target. It names a specific target when a supported cross-build is available.

```sh
ewiz stage . -o /path/to/exports --target linux-arm64
```

For example, the Linux ARM64 job produces `exports/linux-arm64/` with the runtime files and `exports/linux-arm64.entry` with one relative entry path. Stage checks that build, then writes a new target directory. It will not overwrite a target already present. Do not copy the temporary compiler workspace. Transfer each finished directory together with its marker. You can also create the same layout yourself using your existing tooling. Do not place an SDK, credentials, signing seeds or project source files in the exported runtime folders.

```text
exports/
  windows-x64/           windows-x64.entry
  windows-arm64/         windows-arm64.entry
  linux-x64/             linux-x64.entry
  linux-arm64/           linux-arm64.entry
  macos-x64/             macos-x64.entry
  macos-arm64/           macos-arm64.entry
```

Write a portable UTF-8 path in each marker. For example, `bin/MyApp` for a Linux program, `MyApp.exe` for Windows, or `MyApp.app` for Mac. A Mac app's `Info.plist` must name its corresponding Mach-O executable. Keep final signing metadata with the artifact and retain the generated permission bits during transfer. Put a universal Mac bundle in both Mac target slots if it genuinely supports both.

Assemble the six exports on one machine.

```sh
ewiz build exports -o MyApp.ewz --id org.example.myapp --version 1.0.0 --test
ewiz test MyApp.ewz --json
```

The release step checks all native targets and executable headers. It does not run scripts from the exports or start the apps. Keep runtime tests on native hardware or representative virtual machines. Sign and verify native releases with the OS tools before packaging. The `--sign` switch signs the ExeWiz archive for integrity and update continuity. [Native packaging and security](../packaging/README.md) · [Package format limits](../ARCHITECTURE.md#package-contract)
