# EWZ platform qualification

A passing build answers one question. Qualification asks whether the same application produces the right answers, uses the right host services, survives failures and can be installed and removed on a clean machine. This is the test catalog used by the ExeWiz lab. Each row specifies an observable outcome. Keep this catalog versioned with the test runner.

## How to read a run

**Run all** runs the implemented, non-destructive checks. **Language** means the selected source implementation does the work. **Host** means the common Rust launcher or SDK does the work. **Window** means a real rendered window must supply measurements. A headless run leaves those rows untested. **Lab** requires another fixture, implementation or environment. **Device** calls for physical interaction or a hardware rig. **Permission** calls for an explicitly authorized fixture or OS permission. A planned test, an unanswered prompt or a missing toolchain never counts as a pass.

The default network tests bind only to loopback with ephemeral ports and synthetic data. They need no internet access. Tests must never send private documents, real credentials or process data. Use a disposable user for installer, permissions and destructive failure tests. Use test accounts, fake credentials, virtual disks, disposable shares and controlled endpoints. Offer real device and external service tests separately with visible scope and cleanup.

| ID | Area | Check | Evidence | Required result |
| --- | --- | --- | --- | --- |
| B01 | Build | Package identity | Host | Match every source byte and manifest against the reviewed fixture before invoking a compiler. |
| B02 | Build | Native executable | Host | Verify executable format and CPU match the actual host. Mark interpreted and runtime profiles separately. |
| B03 | Build | Reproducible input | Lab | Repack on every OS and compare the complete digest, path case, modes, line endings and archive metadata. |
| B04 | Build | Independent program | Lab | Package a new program without editing ExeWiz. Compare output, files and exits against a direct build. |
| B05 | Build | Toolchain bootstrap | Lab | On a clean account install a pinned compiler pack, verify provenance, then build with no network and an empty cache. |
| B06 | Build | Dependencies | Lab | Resolve exact versions, transitive licenses, target libraries and resources. Reject missing, conflicting or altered inputs. |
| B07 | Build | Cache invalidation | Lab | Change source, SDK, target, compiler or feature flags. Rebuild only affected entries. Recover from corrupt or interrupted writes. |
| B08 | Build | Unsupported features | Lab | Report absent SDK functions, missing CPU features and unsupported runtime behavior before launch. Never silently emulate. |
| B09 | Build | ABI and linking | Lab | Check calling convention, integer widths, alignment, struct layout, callbacks, ownership, symbol visibility and dynamic library discovery. |
| B10 | Build | Language runtime | Lab | Exercise reflection, generated code, exceptions, garbage collection, generics, async and native extensions with precise exclusions per adapter. |
| B11 | Build | Diagnostics | Lab | Syntax and linker errors include original source locations and useful remedies. No partially built app is runnable. |
| L01 | Logic | Functions and state | Language | Add twice, undo, reset and compare each result with the expected integer. |
| L02 | Logic | Numeric limits | Language | Clamp decrement at zero and increment at 999. Reject invalid actions. |
| L03 | Logic | Signed arithmetic | Language | Check 480 signed 16-bit divisions including both extrema and negative odd samples against independent reference bytes. |
| L04 | Logic | Integer and float oracles | Lab | Test overflow policy, shifts, endian order, rounding, NaNs, infinity, signed zero, subnormals, conversions and allowed ULP errors. |
| L05 | Logic | Collections and control flow | Lab | Compare recursion, branches, closures, sort order, duplicates, empty and large collections against golden answers. |
| L06 | Logic | Text semantics | Lab | Round-trip combining marks, emoji, RTL and embedded zeros. Check normalization, indexing, invalid UTF-8 and Unicode case rules. |
| L07 | Logic | Serialization | Host | Round-trip a nested JSON record containing Unicode, null and a large integer. Reject malformed JSON. |
| L08 | Logic | Time and locale | Lab | Verify UTC, time zones, daylight transitions, leap dates, decimal separators, collation and a changed clock. |
| L09 | Logic | Cross-language parity | Lab | Compare every language with independent golden vectors and a direct build using identical versioned inputs and tolerances. |
| S01 | Storage | SDK save and reload | Host | Save and replace a record under an isolated test slot, then read the exact final value. Leave visible Tally data alone. |
| S02 | Storage | SDK boundaries | Host | Reject traversal and invalid slot names. Keep writes in the private save directory. |
| S03 | Storage | Unicode paths | Host | Create, rename, read and delete a file with spaces, accented characters and non-Latin text. Compare all bytes. |
| S04 | Storage | Binary I/O | Language | Read a 2,000-byte fixture and return exactly the expected length and UTF-8 header. |
| S05 | Storage | Truncated input | Language | Reject short input with exit 2 and no stale or partial result file. |
| S06 | Storage | Filesystem semantics | Lab | Test case and normalization collisions, long paths, reserved names, symlinks, hard links, hidden files, metadata and open-file locks. |
| S07 | Storage | Durability | Lab | Interrupt a save, exhaust a quota and deny writes. Last valid data survives. Atomic replacement works across restarts. |
| S08 | Storage | Data migration | Lab | Open real older save schemas, migrate once, roll back and recover corrupt saves. Separate user accounts and application IDs. |
| S09 | Storage | Large and remote data | Lab | Verify sparse and over-4-GiB files, streaming memory bounds, removable media disconnect, remote share loss and retry. |
| S10 | Storage | Databases and archives | Lab | Exercise transactions, locking, rollback, migration, compression, checksums and partial reads on declared formats. |
| P01 | Process | Invalid command | Language | Unknown action returns 2 with empty standard output and preserves user data. |
| P02 | Process | Concurrent children | Language | Run independent counts in parallel. Require each result to match its own request. |
| P03 | Process | Monotonic time | Host | A short timer advances monotonically and records actual elapsed time. |
| P04 | Process | Worker synchronization | Host | Deliver distinct worker messages through a bounded channel and join every worker without lost or duplicated work. |
| P05 | Process | Terminal contract | Lab | Verify quoted Unicode arguments, working directory, pipes, EOF, stderr separation, binary stdin, nonzero exits, Ctrl+C and TTY detection. |
| P06 | Process | TUI | Lab | Exercise terminal resize, small terminals, redirected output, color modes, keyboard navigation and terminal restoration on crash. |
| P07 | Process | Cancellation and timeout | Lab | Cancel builds, transfers and workers while busy. Enforce deadlines, reap descendants and check cleanup. |
| P08 | Process | Load and memory | Lab | Stress thread pools, atomics, reentrancy, allocations, recursion and bounded queues. Check races, leaks, deadlocks and backpressure. |
| P09 | Process | Lifecycle | Device | Verify second launch, multiple windows, backgrounding, sleep, wake, logout, shutdown, crash restart and session recovery. |
| N01 | Network | TCP loopback | Host | Send a framed binary request through a local socket. Read exactly the expected reply within a deadline. |
| N02 | Network | HTTP loopback | Host | Fetch a local HTTP response with status, headers and a Unicode body. Verify exact bytes and content length. |
| N03 | Network | UDP loopback | Host | Exchange a binary datagram and check sender address, length and payload. |
| N04 | Network | Read timeout | Host | Leave a local connection idle. Require a timeout instead of a hang or false success. |
| N05 | Network | IPv6 loopback | Host | Connect over the IPv6 loopback interface and verify the peer. Record unavailable IPv6 explicitly. |
| N06 | Network | Name resolution | Lab | Use a controlled resolver for IPv4, IPv6, IDNA, missing names, address changes and delayed responses. |
| N07 | Network | HTTPS and trust | Lab | Use a local test CA. Verify success for the intended name and rejection of expired, untrusted or mismatched certificates. |
| N08 | Network | Real transport failures | Lab | Inject offline mode, latency, throttling, packet loss, disconnect and reconnection. Verify retry limits, cancellation and idempotence. |
| N09 | Network | HTTP semantics | Lab | Test redirects, pagination, status errors, compression, chunking, ranges, bounded uploads, resumption and rate limits. |
| N10 | Network | Streaming and IPC | Lab | Exercise WebSockets, server events, local sockets or named pipes, message framing, split reads and orderly close where supported. |
| N11 | Network | Proxy and policy | Permission | Test an authorized proxy, firewall denial, network change and restricted local-network access. Verify credential boundaries and no unexpected traffic. |
| N12 | Network | Language bindings | Language | Open a TCP socket from the selected sample, issue a fixed HTTP/1.0 GET, return the exact split eight-byte body and reject a truncated response. |
| G01 | Graphics | Shader compilation | Window | Compile and link the actual vertex and fragment shaders. Record the graphics backend, renderer and version. |
| G02 | Graphics | Cube to sphere | Window | Sample rendered pixels across a complete rotating morph cycle. Require visible color variation and changed frames. |
| G03 | Graphics | Moving images | Window | Capture the moving image panel at separate times. Require distinct nonblank pixels. |
| G04 | Graphics | Frame delivery | Window | Record a complete timed window, frame count, FPS, median and p95 interval, slow frames and raw samples. |
| G05 | Graphics | RGBA math | Language | Compare all 256 premultiplied pixels against an integer oracle across the entire alpha range. |
| G06 | Graphics | Image codec | Host | Encode and decode known RGBA pixels as PNG and match dimensions and bytes. Reject a broken header. |
| G07 | Graphics | GPU correctness | Lab | Verify shaders, buffers, texture sampling, depth, blending, clipping, render targets, resize and readback against reference images with tolerances. |
| G08 | Graphics | Displays and recovery | Device | Test hardware and software renderers, DPI changes, multiple monitors, fullscreen, HDR, vsync, device loss and context recreation. |
| G09 | Graphics | Image formats | Lab | Check orientation, metadata, color profiles, alpha, animated frames, huge images, corrupt input and resource limits for each supported codec. |
| G10 | Graphics | Language rendering | Lab | Execute per-language native drawing and GPU bindings. A shared host renderer measures a different workload. |
| A01 | Media | PCM buffer | Language | Verify little-endian mono PCM output against all 480 reference samples and preserve exact buffer size. |
| A02 | Media | Audio output | Device | Play a consented, volume-limited test tone. Measure sample rate, channels, drift, latency, clipping and dropped buffers with loopback capture. |
| A03 | Media | Input and routing | Permission | Exercise microphone denial, consent and revocation, device changes, mute, Bluetooth and unplugging. Retain no recordings. |
| A04 | Media | Video and sync | Device | Decode reference clips, seek, pause, resize and loop. Measure dropped frames, hardware fallback and audio/video sync. |
| A05 | Media | Camera and capture | Permission | Test mock and physical camera streams, denial, screen sharing indicators, exclusive devices and cleanup on close. |
| U01 | Desktop | Tally interaction | Device | Click and keyboard-test Add, Undo and Reset, verify focus, then close and reopen to check saved state. |
| U02 | Desktop | Input methods | Device | Test pointer, keyboard layouts, IME composition, touch, stylus, wheel, drag and drop, controller and focus transitions. |
| U03 | Desktop | Accessibility | Device | Verify names, roles, reading order, focus, shortcuts, zoom, contrast, screen readers and reduced motion on each OS. |
| U04 | Desktop | Layout and localization | Device | Inspect narrow and high-DPI windows, long translations, bidirectional text, font fallback, theme changes and scaling. |
| U05 | Desktop | OS integration | Permission | Exercise file picker cancellation, clipboard, notifications, links, printers, default handlers and recent files without changing unrelated settings. |
| U06 | Desktop | Automation and agents | Lab | Check typed MCP discovery, version negotiation, missing tools, workspace limits, denied writes, bounded output and cancellation. |
| U07 | Desktop | Input responsiveness | Lab | Trace input to present while building, downloading, animating and cancelling. Account for dropped input and blocked UI time. |
| R01 | Release | First launch | Lab | On a clean standard-user account test bootstrap, file association, double-click, CLI, menu icon, no developer tools and useful diagnostics. |
| R02 | Release | Install and removal | Lab | Verify published digests, app identity, CLI companion, install, launch, clean removal, preserved originals, user settings and reinstall. |
| R03 | Release | Update and rollback | Lab | Exercise signed upgrades, interrupted downloads, partial writes, previous release recovery and settings preservation. |
| R04 | Release | Package rejection | Lab | Reject malformed manifests, wrong architectures, modified bytes, missing notices, duplicate paths and excessive decompressed size before launch. |
| R05 | Release | OS trust | Permission | Verify origin metadata, signature identity, Windows prompts, Gatekeeper, notarization and Linux execution policy on clean machines. |
| R06 | Release | Isolation and privacy | Lab | Verify least privilege for compiler and app, offline policy, scoped files, no secret inheritance, opt-in telemetry and redacted reports. |
| R07 | Release | Resource budgets | Lab | Measure cold and warm starts, build and launch latency, CPU, peak memory, disk, network, handles and long-run growth against agreed limits. |
| R08 | Release | Power and thermal | Device | Run on battery and AC, log power mode and throttling, suspend mid-task and verify safe recovery. |
| R09 | Release | Compatibility matrix | Lab | Test minimum and current OS versions on supported CPUs with clean, upgraded and restricted accounts. Track each missing cell. |
| R10 | Release | Recovery and evidence | Lab | Crash a disposable test build. Require useful diagnostics, bounded logs, exportable reports, reproducible inputs and no private paths or secrets. |

## When a result is publishable

Record the package digest, SDK and runner revision, compiler, host OS and architecture, graphics driver, test data, coverage by tier and raw timings. Preserve failures and skips. Use comparable settings and repeated trials before making a performance claim. Run the same package on native Windows, macOS and Linux runners. A container can isolate a Linux job but shares its host kernel. Keep device checks on actual hardware and use disposable test accounts. The [native testing study](Testing%20native%20EWZ%20applications.md) describes the evidence needed for language bindings and real devices.

Every applicable required row must pass on each claimed target before full qualification. A genuinely unsupported capability needs an explicit scope decision and documented behavior. A missing test or unavailable machine is outstanding work. When an application adds a new API or device, add its success, failure, permission, cancellation, recovery and performance cases here.
