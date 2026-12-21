# ExeWiz 0.5 · format and runtime

## Package contract

The native launcher handles .ewz and .ewiz on demand. The archive format is the same. Installed copies keep the original .ewiz storage paths so that upgrades preserve receipts. A publisher can keep their existing application, engine, installer UI or browser-based game. The two presentation modes set which action is primary on first open. Both permit direct launch and per-user installation. ExeWiz can manage its own copy of an app. If that app runs its own installer or writes elsewhere, those changes are outside the ExeWiz receipt.

Each package is a restricted ZIP or ZIP64 archive containing one UTF-8 `manifest.json`, optional binary `manifest.sig`, and target-specific `payload/<target>/<relative path>` or [shared blob](docs/storage.md) entries. The archive is self-contained. No external build references, shell hooks, automatic elevation or custom installation commands are interpreted. A future remote update is a new complete package.

| Manifest field | Meaning |
|---|---|
| `format` | `exewiz-1` for classic packages, `exewiz-2` for classic packages with Zstandard, `exewiz-3` for shared assets, larger archives and Lua or WASI commands, `exewiz-4` for an explicit subset of native builds |
| `id`, `name`, `version` | Stable app ID, human-readable name and semantic version |
| `mode` | `run` or `install` |
| `update` | Null, an HTTPS URL, or an absolute local path to a replacement package |
| `signer` | Null or a lowercase hex Ed25519 public key |
| `builds` | One portable build (`web`, `lua`, `wasi`) or six native builds in formats 1–3. Format 4 carries one to five distinct native builds, each with a target, entry and sorted list of files |
| File record | Portable path, original byte length, SHA-256 digest of the original file, executable permission and optional `codec` and `storage` |

### Payload compression

The ZIP layer accepts only Stored and Deflate. Standard records have no codec. When [ZipWiz compression](docs/compression.md) wins, the payload at its usual path is a Stored member containing one Zstandard frame. Its file record has `"codec":"zstd"`. Other files can stay in their original representation. A v1 manifest must have no Zstandard records. A v2 manifest must have at least one. A v3 or v4 manifest can use either compression profile. The signature covers this choice. Every extracted file must still match the original length, mode and SHA-256. The reader limits Zstandard windows to 128 MiB, checks for surplus decoded bytes and rejects trailing frames. A generic ZIP extractor cannot reconstruct these apps by itself.

The packager stages the standard package once. It compresses the eligible data from that snapshot, checks each file against the original digest and compares the two complete archive lengths. It publishes only a verified file at a fresh output path. The final manifest selects the minimum launcher version.

If present, the signature covers the exact manifest bytes. Payload integrity comes from the signed file records. The verifier checks size and count limits, ZIP directory consistency, allowed methods and regular file types, portable path rules, member set, target coverage, file hashes, executable flags, entry headers and signature. It compares the package digest again after verification. Unsigned packages remain explicitly unsigned and cannot supply an update source. A valid key is evidence of continuity. Confirm publisher identity through an independent channel.

`ewiz test` verifies the archive before staging. A second pass extracts one target at a time into private temporary storage, checks the tree against the manifest and removes it before the next target. Both passes check the archive digest before and after reading. The last check reopens the original path to detect replacement during the test. The command returns a complete report only after the staging and cleanup checks succeed. It never launches a target.

[Size limits](docs/storage.md#storage-limits) depend on the manifest. Format 3 supports up to 200,000 logical files and 1 TiB of archive data. The local and HTTPS update pipelines retain the earlier copy limit of 4 GiB minus 128 MiB. Larger releases require a direct local installation. Relative paths have a 240-byte ceiling, 32 directory levels and portable ASCII components. No links, dot segments, Windows device names, reserved punctuation or case-insensitive collisions. Source trees must exclude other packages and private keys. Empty directories are not stored. ZIP metadata is intentionally strict. Use the packager to rebuild releases.

## Execution

1. The desktop, interactive terminal and CLI call the same library. `review` validates the archive and compares its path and digest with local consent. Receiving a file does not run its code or contact a remote server.
2. A double-click hands the file to `ExeWiz <package>`, which runs `direct::prepare` without opening a window: full verification, a check that this machine has a build, then either a direct run (a receipt matches the exact path and digest) or one native Yes/No dialog. Yes records the receipt and runs; anything else, including a dialog that cannot be shown, runs nothing. Install-mode packages take the same path and start their own setup. The ExeWiz window opens only without a file, or with `--manage <package>` on Windows and Linux, and is for making, checking and managing packages.
3. Run requires an explicit action or a matching prior approval. A direct launch checks current local permissions again. Install places a verified copy under the user's library, with its own preferences. The default opening action can be registered separately. No persistent service is needed.
4. For an enabled update, the manager stages the candidate next to the file, with HTTPS-only redirects for network sources. It requires the same ID, name, key, mode and update source, coverage of the original targets and a higher semantic version. It checks the original again before replacing it. The receipt is bound to the exact file digest, so an interrupted change cannot grant arbitrary new code permission. Unavailable or rejected updates leave the last verified file available. There is no background polling, change-only patching, key rotation, revocation service or independent freshness guarantee.
5. The engine selects the native build matching the launcher's OS and processor architecture, or the portable entry. Browser apps use a local HTML file. Lua and WASI run in a time-limited ExeWiz worker with [specific host APIs and resource limits](docs/portable.md). A fresh extraction goes to a private directory. Each package path and content digest gets a separate runtime directory, so an update can be staged while the reviewed version is opening. Older version caches can remain until you clear them with the apps closed. On subsequent runs it compares the working files against the reviewed package before reuse. When a tree differs, ExeWiz preserves it under `saved` and creates a clean runtime. The app should use the standard OS data folder for durable saves. Writes beside the executable are preserved separately and are not merged into a new release.
6. The platform layer handles file association, user menu integration, default HTML handler, native launch and download-origin metadata. Native programs run with the user's permissions. ExeWiz does not sandbox or audit the program. macOS Finder events are forwarded by a Swift app bundle to the Rust GUI. Linux uses desktop entries and shared MIME data. Windows uses a per-user file handler and Shell links.
7. Removing a managed installation removes its shortcut, matching receipt, app copy and clean runtime. Changed or busy files are left in place. Opening a standalone file also creates a runtime cache. Users may remove those cached copies when the apps are closed after checking for app-created files.

## Source map

- `src/creator.rs`, `src/builder/` and `src/doctor/` cover project creation, toolchain adapters and read-only compatibility checks.
- `src/runtime/` implements Lua and WebAssembly execution. `src/sdk.rs` implements optional host services. The [SDK](docs/sdk.md) stores per-app state separately from staged files.

- `src/package.rs` and `src/package/` implement target planning, packing and verification.
- `src/dotnet.rs` invokes the .NET SDK only through the explicit `ewiz dotnet` command. The generated recipe uses the same native contract as other languages.
- `src/test_package.rs` verifies all targets by staging them one at a time in temporary directories, without installation, network access or execution.
- `src/tui.rs` and `src/tui/` provide the keyboard-driven builder, library and report. Run from a report checks the digest again and preserves update and approval settings.
- `src/manager.rs` implements consent, signing-key storage, library operations, updates and execution.
- `src/platform/` and `packaging/macos/` implement desktop integration.
- `src/direct.rs` decides what a double-click does. `src/desktop/runner.rs` shows its native dialogs.
- `src/desktop.rs` and `src/desktop/` provide the graphical packager and library. `src/main.rs` implements the CLI.
- `tests/format.rs`, `tests/zipwiz.rs` and `tests/lifecycle.rs` exercise the package and CLI contracts.

## Release test checklist

Test a fresh account and a returning account on each supported OS and CPU. Verify the first-run question on an unknown file, remembered launch, the question again after external modification, read-only media, unsigned and signed sources, interrupted replacement, offline browser handoff, app menu launch, uninstall, native dependencies and platform trust prompts. Check macOS Finder while the host is closed and open. Test Linux on both GNOME and KDE. A correct header and a successful build never certify runtime behavior.
