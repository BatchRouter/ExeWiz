# Package a C# app with ExeWiz

Use your existing .NET SDK, editor and build pipeline. **The .NET SDK publishes the app. ExeWiz packages the published builds.** A C# project needs no ExeWiz SDK, NuGet dependency, installer template or changes to its interface. App users need the ExeWiz launcher for their machine. A self-contained payload includes its .NET runtime, so the user can normally run it without installing .NET separately. Native system libraries and app dependencies still need to be available. [Microsoft's .NET deployment overview](https://learn.microsoft.com/en-us/dotnet/core/deploying/)

| Task | Tool |
|---|---|
| Compile and publish C# | The .NET SDK through `dotnet publish`, Visual Studio publish profiles or your existing CI |
| Build or sign OS-specific components | Your app framework, platform workload or native tooling where required |
| Combine published files and verify their contents | The ExeWiz terminal tool `ewiz` |

## Choose a compatible project

A native ExeWiz package needs **Windows, Linux and macOS builds for both x64 and ARM64**. One portable .NET codebase can produce all six only if its framework, OS APIs and native libraries cover them. WPF and WinForms are Windows desktop frameworks. Publishing for another runtime identifier cannot make a Windows-only interface run there. Use an existing Windows distribution for a Windows-only project. A game built for a browser can instead use the [web package route](packaging.md#build-a-browser-game). [Microsoft's WPF overview](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/overview) · [Microsoft's Windows Forms overview](https://learn.microsoft.com/en-us/dotnet/desktop/winforms/overview)

The [.NET runtime identifier](https://learn.microsoft.com/en-us/dotnet/core/rid-catalog) (RID) is the value for `dotnet publish -r`. The ExeWiz target is the value in your recipe.

| ExeWiz target | .NET RID | HelloWiz entry |
|---|---|---|
| `windows-x64` | `win-x64` | `HelloWiz.exe` |
| `windows-arm64` | `win-arm64` | `HelloWiz.exe` |
| `linux-x64` | `linux-x64` | `HelloWiz` |
| `linux-arm64` | `linux-arm64` | `HelloWiz` |
| `macos-x64` | `osx-x64` | `HelloWiz.app` |
| `macos-arm64` | `osx-arm64` | `HelloWiz.app` |

## Optional publish helper

The helper starts the SDK in the project directory so that a project-level `global.json` can select the SDK. It requires a single executable project that publishes with `dotnet publish -c Release`. Projects that need multiple target framework choices, workload-specific options or a custom bundle layout should use their own build jobs and supply the resulting folders to `ewiz pack`.

ExeWiz 0.3.0 can run `dotnet publish` and prepare a six-target recipe for a conventional executable project. Run it from the ExeWiz checkout or an extracted kit containing the example, with the .NET SDK and `ewiz` available. Use a project you own and trust, since normal MSBuild targets and project build hooks can execute during publishing. The destination directory must be new and outside the project source.

```sh
ewiz dotnet examples/dotnet/HelloWiz/HelloWiz.csproj -o dist/hello-publish --id org.exewiz.hellowiz
ewiz pack dist/hello-publish/recipe.json -o dist/HelloWiz.ewz --compression zipwiz --test
```

The helper writes the runtime-specific folders, two Mac preview bundles and `dist/hello-publish/recipe.json`. It uses the project filename for the expected app host unless you set `--assembly NAME`. A package gets version `1.0.0` unless you add `--version`. Set `--id` to a stable identifier and add `--install` if you want Install to be the default action. This build prepares unsigned release inputs so you can test the package contents. Use your own framework and platform signing process before shipping.

## Publish the sample

Use these manual steps if you already have platform-specific build jobs or want to see exactly what gets packaged. The [HelloWiz project](../examples/dotnet/HelloWiz/HelloWiz.csproj) is a small .NET 10 console app with no extra NuGet dependencies. It prints the operating system and process architecture. Use a .NET SDK that supports `net10.0` to build the sample. For an existing app, use the SDK and workloads that match its target frameworks. Run the commands from the ExeWiz checkout or an extracted kit containing the example, and start with fresh output directories. Each Windows or Linux output folder below contains the complete publish result for that target.

Every command explicitly requests `--self-contained true`. Starting with projects targeting .NET 8, selecting a RID alone leaves the app framework-dependent by default. Keep the native app host enabled. ExeWiz needs the matching executable entry, rather than a managed `.dll` that would be opened through a separately installed `dotnet`. [Microsoft's publish command reference](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-publish) · [Self-contained deployment behavior in .NET 8 and later](https://learn.microsoft.com/en-us/dotnet/core/compatibility/sdk/8.0/runtimespecific-app-default)

### Windows

Use PowerShell. The sample project sets `UseAppHost` explicitly.

```powershell
$project = 'examples/dotnet/HelloWiz/HelloWiz.csproj'
dotnet publish $project -c Release -r win-x64 --self-contained true -o dist/dotnet-demo/windows-x64
dotnet publish $project -c Release -r win-arm64 --self-contained true -o dist/dotnet-demo/windows-arm64
```

### Linux

Use Bash or a compatible shell.

```sh
project=examples/dotnet/HelloWiz/HelloWiz.csproj
dotnet publish "$project" -c Release -r linux-x64 --self-contained true -o dist/dotnet-demo/linux-x64
dotnet publish "$project" -c Release -r linux-arm64 --self-contained true -o dist/dotnet-demo/linux-arm64
```

These RIDs use glibc. A self-contained .NET build can still require system libraries such as ICU, zlib or OpenSSL, and a GUI may need additional graphics libraries. Decide which distributions and versions you support, and test there. An ExeWiz Linux target selects by CPU, so it cannot pick different glibc and musl builds for the same target. [Microsoft's RID catalog](https://learn.microsoft.com/en-us/dotnet/core/rid-catalog) · [Example .NET dependencies on Ubuntu](https://learn.microsoft.com/en-us/dotnet/core/install/linux-ubuntu-decision)

### macOS

Use Terminal on a Mac with Apple's Command Line Tools. The sample uses single-file deployment with native libraries included for extraction. This keeps the local test bundle simple. Single-file deployment is optional for ExeWiz. It does not generally remove the need to ship resources or sidecar files used by your own project. For a production GUI app, use your framework's supported Mac bundle process so it preserves resources, libraries, dependencies and entitlements. [Microsoft's single-file deployment guide](https://learn.microsoft.com/en-us/dotnet/core/deploying/single-file/overview) · [Apple's bundle layout guide](https://developer.apple.com/documentation/bundleresources/placing-content-in-a-bundle)

```bash
(
  set -e
  project=examples/dotnet/HelloWiz/HelloWiz.csproj
  for cpu in x64 arm64; do
    rid="osx-$cpu"
    published="dist/dotnet-demo/publish-$rid"
    app="dist/dotnet-demo/macos-$cpu/HelloWiz.app"

    dotnet publish "$project" -c Release -r "$rid" --self-contained true \
      -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true \
      -p:DebugType=embedded -o "$published"

    mkdir -p "$app/Contents/MacOS"
    install -m 755 "$published/HelloWiz" "$app/Contents/MacOS/HelloWiz"
    install -m 644 examples/dotnet/Info.plist "$app/Contents/Info.plist"
    plutil -lint "$app/Contents/Info.plist"
    lipo -archs "$app/Contents/MacOS/HelloWiz"
    codesign --force --sign - "$app"
    codesign --verify --deep --strict "$app"
  done
)
```

[Info.plist](../examples/dotnet/Info.plist) declares the entry name through `CFBundleExecutable`. In your own app, match that value exactly to the executable in `Contents/MacOS` and use a stable app-specific `CFBundleIdentifier`. The example creates two separate bundles. A complete universal bundle can fill both ExeWiz Mac targets when the entry and all architecture-specific dependencies work for both CPUs. Combining app hosts alone cannot turn separate dependent libraries into universal builds. [Microsoft's macOS publishing guide](https://learn.microsoft.com/en-us/dotnet/core/deploying/macos)

These are local ad-hoc-signed bundles. For a console sample, run the actual executable from Terminal to see its output, for example `./dist/dotnet-demo/macos-arm64/HelloWiz.app/Contents/MacOS/HelloWiz` on Apple silicon. Finder does not supply a console window. For a GUI app, verify the finished bundle opens and displays its own interface before packaging.

### Where to run the build

A plain managed project with compatible dependencies can often publish several RIDs from one SDK host. Begin with the publish job for each target OS and collect its finished artifacts in the recipe's six folders. If a framework or project needs a native linker, workload or vendor build pipeline, use an appropriate host. Native AOT (`PublishAot=true`) normally needs the target OS toolchain. Treat AOT, trimming and single-file deployment as separate changes that require app testing. For example, reflection or dynamic plug-in discovery may affect what you can trim or bundle. [Microsoft's Native AOT cross-compilation guidance](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/cross-compile) · [Single-file compatibility guidance](https://learn.microsoft.com/en-us/dotnet/core/deploying/single-file/overview)

## Create and test the ExeWiz package

Use the [sample recipe](../examples/dotnet/recipe.json). It points at the six release folders under `dist/dotnet-demo`. Paths in the recipe resolve from its own directory. Keep the output outside every input folder. Use a fresh filename for each command that creates a package. Replace `ewiz` with `./ewiz` or `.\ewiz.exe` if using a local tool outside your command search path.

```sh
ewiz check examples/dotnet/recipe.json
ewiz pack examples/dotnet/recipe.json -o dist/HelloWiz.ewz --test
ewiz test dist/HelloWiz.ewz --json
```

Select `"mode": "install"` in a copy of the recipe if you want Install to be the default action. Keep the copy in the same folder or update its paths. ExeWiz manages a verified copy for the current account and calls the app's original entry point. Use a known project recipe in CI. The same recipe works with `ewiz tui examples/dotnet/recipe.json`.

With ExeWiz 0.3.0 you can try the optional `zipwiz` compressor. The regular command above uses the default format settings. Compare output sizes and confirm that the ExeWiz versions you redistribute can open the candidate.

```sh
ewiz pack examples/dotnet/recipe.json -o dist/HelloWiz-compressed.ewz --compression zipwiz --test
```

A passing `test` verifies the archive and stages each target without running it. Run the published executable on each target before shipping. Also open the packaged app through ExeWiz on each intended OS and architecture. Use clean machines or runners, including a machine without a separately installed .NET runtime, and check any graphics, plug-ins and native libraries as well. If the Mac bundle contains symbolic links, it may exceed [the current format's restrictions](../ARCHITECTURE.md#package-contract). Preserve the finished signed bundle and use your existing distribution route when the format cannot carry it unchanged.

## Sign the release before packaging

- **Windows**. Apply your existing Authenticode signing and timestamping to the Windows executable payloads before packing. Verify the signed builds and test the delivered package under the usual Windows trust settings. [Microsoft's SignTool guide](https://learn.microsoft.com/en-us/windows/win32/seccrypto/using-signtool-to-sign-a-file)
- **macOS**. Use Developer ID signing and Apple's notarization process for a public release. The ad-hoc signature in the local example only verifies local bundle integrity. Preserve the final signed bundle and any stapled ticket. For a hardened .NET build that uses the JIT, include the `com.apple.security.cs.allow-jit` entitlement according to your framework's signing flow. Sign nested code in the appropriate order, then sign the finished app. Test the extracted app and downloaded delivery with normal security controls. [Microsoft's .NET signing and entitlement guidance](https://learn.microsoft.com/en-us/dotnet/core/deploying/macos#sign-and-notarize-your-app) · [Apple's notarization guide](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
- **ExeWiz updates**. Sign the finished package with a stable ExeWiz publisher key if you offer updates. Platform signing establishes trust in the native executable. Package signing checks integrity and update continuity for the entire ExeWiz archive. Keep both sets of signing credentials outside every build folder. Rebuild and publish a new app version to pick up .NET servicing updates in a self-contained payload. [ExeWiz update and recovery guide](updates.md) · [Microsoft's .NET deployment overview](https://learn.microsoft.com/en-us/dotnet/core/deploying/)

For a repeatable release, keep three steps in CI. Publish each target, sign and verify the native artifacts, then run `ewiz pack --test` on their finished folders. Use your existing build and release tools for the first two steps.
