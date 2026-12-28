# Native runtime and operating-system services

## Which network operations does each compiled language perform?

### Takeaway

Give N12 credit only for traffic initiated or served by the compiled fixture through its declared APIs. Check the result against what an independent local peer actually received.

### Cited Findings

- At `3a01367`, [the Rust host](../../../src/lab/suite/network.rs) owns both endpoints for N01–N05. N02 compares a fixed HTTP byte string through EOF. [The runner](../../../src/lab/suite.rs#L165) skips Lab rows and routes all implemented N rows to that host. [The catalog](../../reports/EWZ%20platform%20qualification.md) reserves N12 for language bindings.
- TCP preserves a stream without application message boundaries. UDP provides no delivery or duplicate guarantee. Timeout errors can vary by OS. See [RFC 9293 §3.7](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.7), [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html) and [Rust TcpStream](https://doc.rust-lang.org/std/net/struct.TcpStream.html#method.set_read_timeout).
- HTTP/1.1 defines incomplete length-delimited and chunked responses. Retrying a non-idempotent request requires knowledge of its semantics or whether it took effect. See [RFC 9112 §8](https://www.rfc-editor.org/rfc/rfc9112.html#section-8) and [RFC 9110 §9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2).
- Certificate identity matching distinguishes DNS names from IP address entries. Chain validation also checks validity dates. See [RFC 9525 §6](https://www.rfc-editor.org/rfc/rfc9525.html#section-6) and [RFC 5280 §6](https://www.rfc-editor.org/rfc/rfc5280.html#section-6). [Go httptest](https://pkg.go.dev/net/http/httptest#Server.Client) illustrates scoped trust. libcurl exposes [address overrides](https://everything.curl.dev/transfers/conn/names.html) and [CA selection](https://curl.se/libcurl/c/CURLOPT_CAINFO.html).

### Inferences

Proposed as of 21 December 2026. P0 blocks a claim for that feature and target. P1 extends coverage and becomes required where advertised. Use the same reviewed source-only EWZ on physical Windows, Linux and macOS, each on x64 and ARM64. Build locally. Exclude translation, Wasm, bundled executables and interpreter runs. Compare with a direct build of the same source, flags and pinned libraries. Record the actual network library and TLS backend. Calling a host helper or shelling out to curl gives no language credit.

Bind loopback port zero, keep the listener open and pass its address and a fresh challenge over a control pipe. Disable inherited proxy settings and external traffic. Compare redacted peer events, child output and deadlines with a versioned script. Reuse the [catalog](../../reports/EWZ%20platform%20qualification.md) IDs as parents. Store the following subcases separately until [the dispatcher](../../../src/lab/suite.rs#L32) can run them.

| Proposed ID | Test and required observation |
| --- | --- |
| N12.1 P0 | Exercise N01, N04 and N05 via the language. Split a two-byte big-endian length and binary body, then send two frames together. Require exact ordered replies including NUL and FF. Half-close after a partial frame and require truncation. Hold the peer idle and require a bounded timeout. Use a capped reader to force short reads independently of TCP packetization. Repeat on ::1 and reverse roles for server claims. |
| N12.2 P0 | Send empty and five-byte UDP datagrams separately. Match source endpoint and length for each, plus challenge bytes for the second. An empty datagram is a successful receive. Record loss or timeout separately. |
| N12.3 P0 | Parse a 200 response with a five-byte Å雪 body while the connection stays open, then a chunked equivalent. Check status, selected header and bytes. Close after four bytes or omit the last zero chunk. Require an incomplete-body error and no published file. |
| N07.1 P0 | Map ewz.test to loopback inside the client. Trust an ephemeral CA for this process only. Require a matching DNS SAN to succeed, then change one variable at a time to an expired leaf, unknown root or wrong name. Each must fail verification before any HTTP request. Repeat with an IP literal and IP SAN. Keep verification enabled, never alter machine trust and discard keys. |
| N08.1 P0 | Drop the reply after recording a POST. Require one side effect and an uncertain outcome without blind retry. For a retry-enabled GET, drop attempt one and serve attempt two. Require exactly two attempts. Repeat with cancellation during backoff and require only one. |
| N06.1 / N09.1 P1 | Script a local resolver with A, AAAA, missing and delayed replies. Verify the observed destination or classified error. Redirect to a second loopback origin and check that its log contains no synthetic Authorization value. Bound redirect loops. |

### Gaps

- [Current Tally profiles](../../../sdk/conformance/README.md) do not specify HTTP/TLS libraries for every language. Pin these before comparing results. A resolver override tests routing, leaving real resolver integration unverified. Report unavailable IPv6 or trust injection explicitly.

## Can interrupted writes corrupt data or leak resources?

### Takeaway

Test recovery at named save stages on an isolated volume. Separate a process crash from power-loss durability and simulated errors from genuine OS failures.

### Cited Findings

- The [suite](../../../src/lab/suite.rs#L212) runs S01–S03 in the host and uses a language fixture for S04–S05. [Apple documents case-sensitive APFS variants](https://support.apple.com/guide/disk-utility/file-system-formats-dsku19ed921c/mac). Closed versus open handles and [Windows delete sharing](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) affect replacement.
- On Linux, [rename](https://man7.org/linux/man-pages/man2/rename.2.html) can atomically replace an existing name. [fsync](https://man7.org/linux/man-pages/man2/fsync.2.html) on the file alone does not ensure persistence of its directory entry. [SQLite's test strategy](https://www.sqlite.org/testing.html) advances the failure point across allocations and I/O calls, testing single and persistent failures.

### Inferences

| Proposed ID | Test and required observation |
| --- | --- |
| S06.1 P0 | Probe the volume with exclusive creates for A/a and composed/decomposed é. Compare the language result with native file identity, enumeration and content. Expect distinct files or a collision matching the probe. Never overwrite the first file silently. Test long paths and reserved names separately from EWZ member rules. |
| S06.2 P0 | Hold the destination open in a second process. Exercise Windows sharing with and without delete permission. On POSIX, read through the old descriptor after replacement. Expect the native sharing result, intact old bytes on refusal and complete new bytes on success. Release and retry. For confined saves, point a link at a disposable sibling sentinel and require it unchanged. |
| S07.1 P0 | Seed a valid save A. Stop the writer after temporary creation, partial write, file flush, same-directory replacement and directory sync where supported. Kill only the writer at each barrier. On fresh open require A before replacement and B after confirmed replacement. Concurrent readers see only complete A or B. Require stale-file recovery and a successful next save. |
| S07.2 / P08.1 P0 | Intercept the fixture's allocator and file operations. Fail call k once, then from k onward, resetting A each time. Sweep until the fault no longer fires. Include short writes, no space, permission denial and failed flush. Record operation and ordinal. Require bounded failure or a documented recovery, no false durable success and an intact committed record. Test fatal allocation policies in a supervised child. |
| S07.3 / S09.1 P1 | Repeat real quota exhaustion on a disposable bounded volume. Stream markers around 2³² with 64-bit offsets and a fixed buffer. Verify lengths, marker bytes and memory ceiling. Never fill the system drive. |

### Gaps

- [S07](../../reports/EWZ%20platform%20qualification.md) needs a declared durability guarantee by filesystem and commit stage. A genuine power interruption requires a dedicated rig. Missing link privileges or quota fixtures leave those checks open.

## Do cancellation, concurrent work and runtime shutdown release everything?

### Takeaway

Keep one child alive across repeated operations. Observe cancellation request, completion, resource release and process exit separately.

### Cited Findings

- [P02](../../../src/lab/suite.rs#L289) runs independent child commands. P04 uses four Rust senders and four queue slots. [Tally](../../../sdk/conformance/README.md) starts a new process per event. [Rust's pipe documentation](https://doc.rust-lang.org/std/process/struct.Stdio.html#method.piped) explains why draining both output streams concurrently matters.
- [Windows CancelIoEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex) can race normal completion. [.NET cancellation](https://learn.microsoft.com/en-us/dotnet/standard/threading/cancellation-in-managed-threads) is cooperative. [Tokio](https://docs.rs/tokio/latest/tokio/macro.select.html#cancellation-safety) identifies read_exact as unsafe to abandon and restart blindly. [Java HttpClient](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html) requires streaming bodies to be consumed, closed or cancelled.
- [Windows jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) support termination on last handle close. Process-group signalling and waiting for children are separate operations on [Linux](https://man7.org/linux/man-pages/man2/kill.2.html) ([wait](https://man7.org/linux/man-pages/man2/wait.2.html)) and [macOS](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kill.2.html) ([wait](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/wait.2.html)).
- [Go](https://pkg.go.dev/runtime#KeepAlive), [.NET](https://learn.microsoft.com/en-us/dotnet/api/system.gc.keepalive?view=net-10.0) and [Java](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/Reference.html#reachabilityFence(java.lang.Object)) expose explicit reachability controls. [Go race detection](https://go.dev/doc/articles/race_detector) requires cgo, which the [current Go build](../../../src/lab/source.rs#L111) disables.

### Inferences

| Proposed ID | Test and required observation |
| --- | --- |
| P05.1 P0 | Pass quoted Unicode arguments, an empty argument and binary stdin. Interleave output above pipe capacity on both streams, close stdin and exit 17. Check argv, directory, EOF, stream hashes and exit code. A private sentinel handle must remain inaccessible. |
| P07.1 P0 | Freeze before submission, mid-body and after completion. Cancel twice, release the barrier and wait. Require one terminal outcome, no publication on pre-commit cancellation and preserved success after completion. Race the two events separately and accept either consistent outcome. Resume at the exact byte offset or discard the stream. Verify the next request. |
| P07.2 P0 | Run a child with a grandchild holding a pipe. Record both identities. Test cooperative stop and an intentionally unresponsive fixture. Enforce a monotonic deadline, then terminate the dedicated job or process group. Wait for direct children and independently verify both exits and pipe EOF. Forced cleanup fails the cooperative case. |
| P08.2 P0 | Pause the consumer of a capacity-one queue. Start four producers, each with 256 unique IDs. Observe backpressure, release, join and require 1,024 distinct completions and the same atomic count. Repeat with a blocked producer cancelled and a callback re-entering the API. Account for each accepted ID exactly once. |
| B10.2 P0 | Retain an owner across pending I/O under allocation pressure. Check bytes at completion. Exercise explicit close, scope exit and error unwinding. Require one release after last use, no callbacks after shutdown and no stale access on reuse. For managed profiles record actual collections where observable. Never require finalization at a fixed time. |
| P08.3 P0 | Warm up, then repeat 100 success, cancellation and injected-error cycles in one process. Require zero outstanding fixture-owned sockets, handles, buffers, workers and temporary files after each drain. Compare [Windows handle counts](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesshandlecount), [Linux descriptors](https://man7.org/linux/man-pages/man5/proc_pid_fd.5.html) or [Mac leak traces](https://developer.apple.com/library/archive/documentation/Performance/Conceptual/ManagingMemory/Articles/FindingLeaks.html) against baseline. Investigate sustained growth separately from allocator retention. |
| P08.4 P1 | Repeat under supported [AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html), [ThreadSanitizer](https://clang.llvm.org/docs/ThreadSanitizer.html) or Go race builds separately. Require no findings. Persist tool, flags, schedule seed, barrier trace and first failing iteration. Rerun the release build independently. |

### Gaps

- These are proposed tests. No host or language received a pass in this study. Set per-profile deadlines, memory budgets and expected background pools before execution. An unavailable detector leaves a coverage gap. A clean run covers only observed interleavings.
