# Tally SDK checks

Each source-only sample controls the same native window. Use **Add**, **Undo** and **Reset**, or press Right, Left and R. Escape closes the window. Opening the sample again restores its count. The window uses one ExeWiz renderer, so the language implementations only need to agree on the behavior.

## Build and run

Use a source checkout of this branch. ExeWiz 0.5.1 cannot open these experimental packages. Build both launchers with the desktop dependencies from the [build guide](../../packaging/README.md).

```sh
cargo build --locked --bins
./target/debug/ewiz lab pack samples
./target/debug/ewiz lab check samples/Tally-rust.ewz
./target/debug/ewiz lab open samples/Tally-rust.ewz
```

Choose a new directory for the pack step. Use the same build of ExeWiz to open the result. For a desktop test, open a generated file with the new ExeWiz launcher and confirm the build. The launcher leaves the default system file handler unchanged until you explicitly enable it.

| File suffix | Required tools | Execution |
| --- | --- | --- |
| rust | Rust compiler and native linker | Native |
| go | Go 1.21 or newer | Native, cgo disabled |
| c | C17 compiler and linker | Native |
| cpp | C++17 compiler and linker | Native |
| csharp | .NET 10 SDK and Native AOT prerequisites | Native AOT, first restore can download dependencies |
| java | JDK 17 or newer | JVM compatibility |
| js | Node.js 22 or newer | Node compatibility |
| python | Python 3 | Python compatibility |

On Windows, start from the matching Visual Studio Developer Command Prompt for C and C++. On macOS, install the Command Line Tools. The systems above rely on developer tools already on the host. A compiler distribution, offline dependency provisioning and native profiles for the three runtime-based samples remain open work.

## Contract

The lab archives contain a manifest, source and the matching [SDK v1 helper](../../docs/sdk.md). The host checks the entire archive against the built-in reference before reading any member or launching tools. Altered, additional and unrecognized files fail closed. These fixtures cannot install third-party code or define their own build commands. An ordinary project needs a separate review and packaging flow.

The host passes the current count and an event as two arguments. Each implementation validates the save slot through its helper, rejects an invalid slot and returns a decimal count from 0 to 999. Unknown events must return 2 with no standard output. The host writes successful changes through the SDK. It starts a fresh process for each event so this test can inspect exit status and output. A production interactive app would normally keep its process alive.

The check command exercises increment, decrement, both limits, reset, invalid event handling and an isolated test slot. It leaves the visible tally unchanged. The native window is shared by all eight variants. A matching screenshot tests that renderer and its event handling. It does not show that each language can draw its own native widgets.
