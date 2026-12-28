# Native build and distribution tests for source-only EWZ

## Can a clean machine build from declared inputs offline?

### Takeaway

Start with an independently written, single-file Go command. Repeat on physical x64 and ARM64 machines for each of Windows, Linux and macOS. Use one reviewed source archive across all six cells. Provision native tools separately. Exclude embedded executables, interpreters, WebAssembly and translation.

### Cited Findings

- At revision `cb80d13`, [Tally](../../../src/lab.rs) matches complete built-in archives before compiling. The separate [Go experiment](../../../src/lab/source.rs) accepts a reviewed digest and canonical two-file archive, creates a module and invokes `go` by name. It selects the local toolchain, disables cgo and module downloads, checks the output and publishes without overwriting an existing file. It never runs that program. [Go documents](https://go.dev/doc/toolchain) that `local` selects the bundled toolchain. This leaves its exact version dependent on the selected installation.
- [Bazel's hermeticity guide](https://bazel.build/basics/hermeticity) describes isolating tools and libraries from host installations. [Go's module reference](https://go.dev/ref/mod#authenticating) distinguishes module selection from checksum verification. With the checksum database disabled, a missing checksum can be accepted without independent verification.
- [Cargo vendor](https://doc.rust-lang.org/cargo/commands/cargo-vendor.html) copies remote dependency sources and prints source replacement configuration. [Cargo build](https://doc.rust-lang.org/cargo/commands/cargo-build.html) combines locked resolution and offline mode in `--frozen`. [Build scripts](https://doc.rust-lang.org/cargo/reference/build-scripts.html) can execute during compilation.

### Inferences

The IDs below are proposed subcases of the [qualification catalog](../../reports/EWZ%20platform%20qualification.md). P0 blocks a claim for the affected profile and host. P1 measures a stronger property and becomes mandatory when advertised. Record missing implementations as planned, and unavailable hosts or tools as untested.

| ID | Fixture and expected evidence |
| --- | --- |
| B05.1 P0 | Start with a clean standard account, no development tools or caches, and denied network access. Try to build. Require a specific missing prerequisite and no published output. Provision an authenticated, version-pinned offline tool pack separately, including required OS SDKs or a recorded system baseline. Repeat with empty writable caches. Keep pack provenance, hashes, compiler/linker paths and versions, target, flags and a process-tree network trace showing zero attempts. A modified pack must fail before use. |
| B05.2 P0 | Repeat with an unrelated compiler first on PATH, user config, alternate include paths and a warm global cache. Require the declared tools and inputs or an explicit refusal. Compare file reads and child commands against the declared roots. Check that the network monitor detects a synthetic denied request in a separate control run. |
| B06.1 P0 | For today's Go profile, try an undeclared third-party import. Expect failure without download or output. For a future dependency profile, build an app → library → leaf graph with a target-specific dependency. Capture the selected graph, source hashes, licenses, SDK and resource list. Try a missing leaf, altered bytes, stale lock, conflicting versions and missing target library separately. Reject each before running unverified code. Keep the lock unchanged. Test a valid vendored Rust graph with `cargo build --frozen` and isolated Cargo configuration. |

### Gaps

The [current adapters](../../../src/lab.rs) invoke installed commands, including direct `rustc` for Tally. The Cargo fixture requires a separate adapter. A clean offline compile after provisioning cannot establish that the compiler itself can be installed offline.

## Do clean, incremental and interrupted builds agree?

### Takeaway

Publish separate verdicts for archive identity, target-specific binary reproducibility and program behavior. Compare every incremental result to a clean build of the same revision.

### Cited Findings

- [Reproducible Builds](https://reproducible-builds.org/docs/definition/) requires bitwise equality of specified artifacts under declared inputs and conditions. [The Go packer](../../../src/lab/source.rs) normalizes CRLF to LF and fixes ZIP timestamps.
- [Cargo](https://doc.rust-lang.org/cargo/reference/build-scripts.html#change-detection) uses modification times for `rerun-if-changed`. [Go's build cache](https://pkg.go.dev/cmd/go#hdr-Build_and_test_caching) can miss changes to C libraries imported through cgo. That risk applies if a future adapter enables cgo.
- On Linux, [fsync(2)](https://man7.org/linux/man-pages/man2/fsync.2.html) distinguishes syncing a file from persisting its directory entry.

### Inferences

| ID | Fixture and expected evidence |
| --- | --- |
| B03.1 P0 / B04.1 P0 | Use `ewiz lab pack-go main.go Sum.ewz` with LF and CRLF copies in separate directories. Compare entire archive hashes across hosts. Use `ewiz lab compile-go Sum.ewz --sha256 <reviewed-digest> <new-output>`. Independently verify native process architecture and run both that output and a direct build. Require stdin `2 -5 9\n` → stdout `6\n`, empty stderr, exit 0. For `2 x\n` require empty stdout, stderr `invalid\n`, exit 2. Check exact bytes and absence of unexpected files. |
| B03.2 P1 | Rebuild twice in independent clean roots for the same target, toolchain and flags. Vary user, path, clock, locale and job count. Compare the declared pre-signing artifacts byte for byte. Preserve both hashes and first differing section. Report signing and timestamping separately. Never require PE, ELF and Mach-O files to match each other. |
| B07.1 P0 | Change a same-length source constant while preserving mtime. Then vary a generated input, dependency, SDK, compiler, linker, CPU baseline and feature flag individually. Record cache key components, actual hits and rebuilds, output hash and behavior. Require correct invalidation, no cross-target reuse and parity with clean builds. P1 measures reuse of unchanged independent work. |
| B07.2 P0 / P07 / B11 | Race two writers for one key, truncate a cached output, exhaust space and stop the process during compilation, linking and publication in separate runs. Require no runnable partial output, leaked descendants or stale approval. Preserve prior good work. Retry from a fresh process, verify the artifact and run the oracle. Save stage, exit, diagnostics, tree inventory and before/after hashes. Test power loss separately on disposable storage. |

### Gaps

[The suite](../../../src/lab/suite.rs) runs Host and Language rows automatically and initializes Lab rows as planned. [Tally builds in a temporary directory](../../../src/lab.rs). A fast second run alone gives no evidence of an ExeWiz cache hit or crash durability.

## Can users install, update and recover without bypassing OS protections?

### Takeaway

Test the downloaded launcher, compiler pack, signed source and locally generated program separately. Keep policy enforcement enabled and record the precise stage of any block.

### Cited Findings

- [Microsoft SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) checks download reputation. [Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview) can block unknown unsigned code at execution. [Apple Gatekeeper](https://support.apple.com/guide/security/gatekeeper-and-runtime-protection-sec5599b66df/web) checks downloaded software and tracks provenance. [Linux execve](https://man7.org/linux/man-pages/man2/execve.2.html) can return EACCES on a noexec mount.
- [ExeWiz's existing updater](../../../docs/updates.md) checks identity, signature and forward version movement. Portable and installed copies have separate preferences. Recovery is manual. [The Update Framework](https://theupdateframework.github.io/specification/latest/) distinguishes replaying older versions from withholding fresh metadata.

### Inferences

| ID | Fixture and expected evidence |
| --- | --- |
| R01.1 / R05.1 / R09 P0 | Test minimum and current supported OS builds, clean and restricted users. Download through the ordinary browser, retain origin metadata and try CLI, association and desktop launch. Capture signer, prompts, policy state, process architecture and exact denial. Record Windows reputation and execution events separately, Mac Finder and notarization outcomes, and Linux executable versus noexec paths. A correct policy refusal passes a denial test only. |
| R06.1 P0 | In a disposable account, give the parent a fake secret and create a synthetic file outside the permitted build roots. Use a reviewed probe to check inherited access, writes and network separately for compiler children and app. Reject forbidden hooks before execution. Require no elevation, no secret inheritance or disclosure, and access matching each declared policy. Keep redacted audit events and unchanged file hashes. |
| R03.1 P0 | Sign source versions 1.0.0 and 1.1.0 with a test key. Save a counter at 17. Verify opt-out, then update each copy separately. Try wrong key, changed app ID, altered same version, downgrade, truncated transfer, compiler failure, policy denial and interruption before and after receipt replacement. Require a verified launchable version or explicit recovery, no mismatched approval and intact saves. Record package, toolchain, output and receipt identities across restart. |
| R03.2 / S08 / R02 P0 | Disable updates, verify and reapprove archived 1.0.0. Test compatible and incompatible save migrations with a backup. Require 17 after recovery or an explicit compatibility error without overwriting data. Remove and reinstall. Compare association, shortcuts, cache, original archive, settings and unrelated files against the initial inventory. |

### Gaps

The [preview](../../../README.md) describes unsigned Windows/Linux kits and ad-hoc signed Mac apps. [Native programs run with user permissions](../../../ARCHITECTURE.md). Source-package updates, isolation and freshness guarantees need independent evidence. These fixtures are proposals as of 21 December 2026. No machines were qualified in this study.
