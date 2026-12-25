# Native execution on Windows, macOS and Linux

## What could a single native EWZ deliver?

### Takeaway

Prototype one source or restricted intermediate representation as the downloadable app. Give each OS and CPU a separately installed native ExeWiz compiler and runner. Test two output paths independently. The first writes an ordinary executable on the recipient’s machine. The second runs generated machine code in a dedicated native worker.

### Cited Findings

- The [0.5 format](../../../ARCHITECTURE.md) carries prebuilt native files, web content, Lua or WASI. Its signature is optional, covers the manifest and binds the payload through file records. [The existing design](../../plan.md) proposes packaging WebAssembly. Both proposals for local native generation here require a new package contract. [The December launch measurements](../../launch.md) compare a prebuilt executable with Wasmtime and exclude package checks.
- [ExeWiz’s current target selection](../../../src/manager.rs) uses the launcher's compile-time architecture. Windows can present an emulated CPU to a process. Microsoft documents [IsWow64Process2](https://learn.microsoft.com/en-us/windows/win32/api/wow64apiset/nf-wow64apiset-iswow64process2) and the [limits of other CPU queries under emulation](https://learn.microsoft.com/en-us/windows/arm/apps-on-arm-x86-emulation). Apple supplies [sysctl.proc_translated](https://developer.apple.com/documentation/apple-silicon/about-the-rosetta-translation-environment/) for Rosetta. Linux [binfmt_misc](https://docs.kernel.org/admin-guide/binfmt-misc.html) can dispatch foreign binaries to an emulator.

### Inferences

- Both routes meet the narrower requirement of zero PE, Mach-O, ELF or Wasm programs inside the downloadable EWZ. If the owner also wants zero standalone executable files generated on disk, only the worker route addresses that extra requirement. Native code still needs executable memory, and users need a compatible installed host.
- Keep one package with two declared entry points for desktop and terminal. A trusted installed launcher can own associations and menu entries, invoke the selected entry, and relay terminal I/O and exit codes. A first-run build should show progress and cancellation. A policy denial should explain the missing capability without attempting emulation or silently switching execution models.
- For each of six native hosts, report package digest, physical runner architecture, compiler target, generated code architecture and observed process architecture. Verify the launcher and worker separately. Use genuine hardware or documented native virtualization. Cross-compiling six object files proves only emission. For Linux also record the host configuration and any emulation handlers.

### Gaps

- No six-host native run or policy test is claimed here. The original CLI timing results cannot rank these paths. Measure cold compilation, warm launch, wall time through first output or frame, disk growth, peak memory and correctness. Keep the same input and policy on every path.

## What changes on macOS?

### Takeaway

Treat the signed host, a generated Mach-O file and code in memory as three separate cases. Start with a Developer ID distribution prototype outside the store and test a narrowly entitled, separately sandboxed worker.

### Cited Findings

- Apple’s [notarization requirements](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) cover submitted software, including signed executables and Hardened Runtime. The [helper tool guide](https://developer.apple.com/documentation/xcode/embedding-a-helper-tool-in-a-sandboxed-app) explains why Clang applies an ad hoc signature for Apple silicon and how signing changes for distribution. [Library validation](https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.security.cs.disable-library-validation) normally restricts libraries in a hardened process to Apple or the same team.
- Apple’s [JIT guide](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon) specifies the allow-jit entitlement for MAP_JIT in hardened apps, one such region, and protected writes. Apple silicon enforces per-thread write/execute protections even without Hardened Runtime. The guide requires validation of callback inputs and describes instruction cache handling.
- [App Sandbox](https://developer.apple.com/documentation/xcode/configuring-the-macos-app-sandbox) is a kernel-enforced control. [XPC services](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingXPCServices.html) can have separate sandbox privileges. Merely launching a child that inherits the same sandbox offers no comparable privilege separation.
- [App Review Guidelines 2.4.5 and 2.5.2](https://developer.apple.com/app-store/review/guidelines/) restrict downloading or installing other programs and executing code that changes app functionality. [Apple’s agreement](https://developer.apple.com/support/terms/apple-developer-program-license-agreement/) distinguishes Mac distribution outside the store from the channels listed at the start of section 3.3.

### Inferences

- An ad hoc signature on a local executable does not establish Developer ID provenance or provide a notarization ticket for that output. Do not promise Gatekeeper acceptance based on the launcher’s signature. A locally generated dynamic library would face the host's library validation. Keep that protection enabled.
- Installing a compiler and writing a file does not itself require JIT memory. A worker mapping generated instructions must meet the applicable executable-memory policy even when compilation happened earlier. Test the narrow documented route first. The earlier Wasmtime-specific entitlement discussion in [findings](../../findings.md) cannot establish requirements for a different compiler.
- Put any necessary dynamic-code capability in the worker alone. Leave account data, approval receipts, update checks and user-selected resources in a broker. Avoid promising App Store distribution for a general-purpose app runner.

### Gaps

- Test a real Developer ID-signed, hardened, notarized package, on Intel and Apple silicon, from a browser download with intact origin metadata. Check first launch, relaunch after reboot, offline use, sandbox denials and a host update. The documents do not guarantee approval of this product or seamless launch of the locally generated file.

## What changes on Windows?

### Takeaway

A publisher signature on ExeWiz does not sign a newly generated PE. Windows can restrict executable files and generated code through different controls.

### Cited Findings

- [Authenticode](https://learn.microsoft.com/en-us/windows/win32/secbp/understanding-pe-signatures) binds a signature to executable content via a file-specific digest. Microsoft advises [signing each distributed binary](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/smart-app-control). [Smart App Control](https://learn.microsoft.com/en-us/windows/apps/develop/smart-app-control/overview) in enforcement mode can block unknown unsigned files. [SmartScreen](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation) evaluates downloaded files and can warn even on signed releases.
- [Process dynamic-code policy](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-process_mitigation_dynamic_code_policy) can prohibit generating or modifying executable code. [AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) restricts resources and credentials. Microsoft documents [launching a process with explicit security capabilities](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer).

### Inferences

- A generated executable’s file trust is independent of the EWZ signature. A generated-memory worker still faces process mitigations. The [earlier open signing question](../../sources.md) has a definite answer for separate PE files. The reviewed documentation gives no blanket acceptance rule for memory generated inside a signed host.
- Test the worker inside an AppContainer with an explicit capability set, per-app storage and a broker for selected handles. Check file trust, application-control policy and dynamic-code policy independently. Keep the controls enabled and report denials.

### Gaps

- Test on Windows x64 and native ARM64 with Smart App Control enforcement, managed application-control rules and a process denying dynamic code. Record results for each model, including launch from Explorer and a real terminal. The documentation alone cannot predict a reputation verdict.

## What changes on Linux?

### Takeaway

An ordinary executable can fail on a non-executable mount. A worker that changes memory protections can fail under a different policy. Ubuntu or Mint success cannot establish Fedora or enterprise compatibility.

### Cited Findings

- [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html) documents access failure for noexec mounts. [systemd MemoryDenyWriteExecute](https://www.freedesktop.org/software/systemd/man/258/systemd.exec.html#MemoryDenyWriteExecute=) can also reject transitions to executable memory.
- Linux [SELinux hooks in v6.12](https://github.com/torvalds/linux/blob/v6.12/security/selinux/hooks.c#L3563-L3573) check executable anonymous mappings under applicable conditions. [The mprotect path](https://github.com/torvalds/linux/blob/v6.12/security/selinux/hooks.c#L3651-L3660) also checks modified file-backed mappings. The [earlier Linux finding](../../findings.md) assumes a writable-to-executable transition suffices.
- [Landlock](https://docs.kernel.org/userspace-api/landlock.html) allows runtime ABI discovery, file restrictions and version-dependent network restrictions. Existing descriptors can retain earlier access. [Seccomp](https://docs.kernel.org/userspace-api/seccomp_filter.html) filters system calls and requires additional controls for a sandbox.

### Inferences

- Correct the earlier SELinux assumption. Avoiding simultaneous writes and execution is useful, but cannot guarantee policy approval. Test both launch paths with SELinux enforcing and log the relevant policy context.
- Before running generated code, close unrelated descriptors, constrain files and process creation and use a broker for network grants. Port-based controls alone cannot enforce a hostname policy. Fail closed if a promised isolation feature is unavailable.

### Gaps

- Exercise both CPU architectures on supported distributions with a non-executable cache mount, restricted memory policy, missing Landlock features and ordinary desktop settings. Record library ABI and display backend alongside the result.

## Where should compilation and cache trust begin?

### Takeaway

Treat compilation itself as a privileged decision. Treat cached machine code as executable input. A user’s approval for one source package cannot authenticate a replacement machine-code cache.

### Cited Findings

- [LLVM’s security policy](https://llvm.org/docs/Security.html) explicitly excludes many malicious-input issues in frontends, optimizers and code generators from its security scope. It warns that source or bitcode can cause arbitrary execution in the compiler. [ExeWiz’s existing trust model](../../../ARCHITECTURE.md) verifies data before launch and gives native programs normal account permissions.
- [The previous cache proposal](../../findings.md) relies on a stored hash. [Wasmtime's deserialization contract](https://docs.rs/wasmtime/latest/wasmtime/struct.Module.html#method.deserialize_file) illustrates the wider risk of cached native code. A mapped file may need to stay unchanged while executable pages remain in use. This example concerns trust boundaries only, with no Wasm dependency proposed.

### Inferences

- Keep metadata inspection and MCP discovery free of compiler invocation. Check bounded package structure, signing status, source digest, declared capabilities and explicit consent first. Isolate both compiler and worker from account credentials and the launcher. Forbid package-supplied build scripts, toolchain paths, plugins, shell commands and automatic dependency downloads. Enforce CPU, memory, output and wall-time limits in each phase.
- A fixed host API alone cannot constrain arbitrary native code. Keep the worker separate from the broker, authenticate its requests and grant only designated resources. Never send launcher secrets or inherit unrelated handles. Until enforcement has passed negative tests, label the path as trusted native code with account access.
- Key a cache by reviewed package digest, compiler build, target ABI, CPU feature set, SDK ABI, options and applicable isolation policy. Build in a private temporary location. A broker should own publication and prevent the application worker from modifying executable entries or metadata. Publish complete entries atomically. Validate provenance, permissions and contents before use and retain an immutable reference for the execution lifetime. A hash next to a file is inadequate when both are writable by the same adversary. If reliable isolation is unavailable, skip persistent native caching for the prototype.
- Test corruption, replacement of both bytes and metadata, simultaneous first launches, crashes during compilation, permission revocation, downgrade, toolchain changes and an attempted write from the guest. Keep the old reviewed version recoverable after a failed update and never reuse its consent for unrelated code.

### Gaps

- Define whether the threat model includes malicious processes running as the same user. A private directory alone cannot establish that boundary. No source reviewed demonstrates a complete six-platform sandbox for this new execution model. Require separate demonstrations for file, network, process, clipboard, GPU and device access before describing them as restricted.
