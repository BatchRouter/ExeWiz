# Build once with Lua or WebAssembly

Use one portable entry when your program fits the built-in host. ExeWiz 0.4 runs these commands directly on the recipient's machine. No separate Lua interpreter, Wasm toolchain or development SDK is required. The preview kits include the runtimes on Windows and Linux x64 and ARM64, and on Intel and Apple silicon Macs. Interactive Finder launch and file association still need review on both Mac architectures.

| Choose | Best for | Entry |
|---|---|---|
| Lua 5.4 | Short scripts, calculations and persistent text saves | `main.lua` |
| WASI Preview 1 | Command-style WebAssembly from a compatible compiler | `main.wasm` |
| Web | Interactive graphics, audio, browser games and user interfaces | Local `index.html` and assets |
| Native | Existing applications or games needing a native window, substantial resources or direct system integration | Six platform builds |

The portable command runtimes return text after the command finishes. They provide no interactive stdin, windowing, graphics, raw filesystem access, arbitrary networking or long-running process support. For interactive apps, start with the [browser game](packaging.md#build-a-browser-game) or [native build guide](build.md).

## Try a Lua app

From the extracted kit, run these commands with fresh filenames. Windows PowerShell also accepts `./ewiz.exe`. An existing output is never replaced.

```sh
./ewiz new Counter --language lua
./ewiz doctor Counter
./ewiz dev Counter
./ewiz build Counter -o Counter.ewz --test
./ewiz run Counter.ewz
```

Approve the last step if you trust this program. Open the same package again to see the counter advance. The development preview has a separate identity. Signing a release with `--sign` keeps its saves available across versions from that key and app ID. An unsigned package gets its own storage by content digest. Rebuilding different unsigned bytes starts a new counter.

The [Lua source](../examples/portable/Counter/main.lua) uses `ewiz.name`, `ewiz.read_save(slot)` and `ewiz.write_save(slot, text)`. You can also read `ewiz.id`, `ewiz.version` and `ewiz.target`. Only the base language, strings, tables, math and UTF-8 helpers are available. Loading modules and files, invoking processes, native extensions and general system calls are disabled. The [SDK guide](sdk.md) explains save limits.

## Try a WebAssembly command

```sh
./ewiz new Greeting --language wasi
./ewiz doctor Greeting
./ewiz build Greeting -o Greeting.ewz --install --test
./ewiz run Greeting.ewz
```

The starter contains a small, editable [WebAssembly text program](../examples/portable/Greeting/main.wat) and its compiled form. When you edit the text, pass the text file explicitly to `ewiz build Greeting/main.wat -o Updated.ewz --test` or assemble it into a **new output** and pass the new binary to the builder. A folder build selects `main.wasm`. It does not recompile the adjacent text file.

```sh
./ewiz wasm Greeting/main.wat -o Changed.wasm
./ewiz build Changed.wasm -o Changed.ewz --test
```

You can also use the output of a language compiler that targets WASI Preview 1. Supply a core WebAssembly binary with a no-argument, no-result `_start` export. Only function imports from `wasi_snapshot_preview1` are accepted. The [Wasmi WASI implementation](https://docs.rs/wasmi_wasi/latest/wasmi_wasi/) checks imported names and function signatures when validating the module, before any guest code runs. Browser modules expecting JavaScript glue, Emscripten-specific imports and component-model binaries need a different build. No host files, sockets or system environment are inherited by the guest. The app receives its name as its first argument, `EXEWIZ_APP_ID` and `EXEWIZ_APP_VERSION`. Standard output and errors share a text buffer.

## Execution limits

Each run uses a separate worker process. These limits suit small commands. Treat packages from unknown authors as untrusted software, even after a successful test.

| Resource | Lua | WASI |
|---|---|---|
| Entry file | 8 MiB UTF-8 source | 32 MiB binary |
| Runtime memory | 32 MiB Lua allocation limit | One linear memory up to 128 MiB |
| Execution budget | Hook after each 10,000 instructions, about 50 million total | 100 million Wasmi fuel units |
| Clock time | 15 seconds | 15 seconds |
| Output | 64 KiB | 64 KiB |

These are interpreter limits. They do not measure total OS process memory. The host can terminate an overlong command. `ewiz test` verifies, stages and compiles the entry for validation without starting it. It cannot prove the command will finish, link every imported function, draw a user interface or provide the intended behavior. Run release candidates separately on representative devices.

## Using a recipe

Use `"target": "lua"` or `"target": "wasi"` with one clean folder and a relative entry path. A single portable record covers every supported launcher. Do not mix it with native records. Only the entry is accessible to these command runtimes. A folder selected in a recipe may contain extra files that would ship with your app, so keep secrets out of it. The CLI builder can take a single `.lua` or `.wasm` file directly.
