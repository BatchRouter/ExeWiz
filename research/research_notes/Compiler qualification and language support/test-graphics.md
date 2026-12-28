# Native graphics, desktop, media and performance qualification

## Which work did each language perform?

### Takeaway

Give a language credit for the buffers, calls and results its locally compiled process produced. Test the shared Rust renderer once per host configuration and exercise the complete path with each binding. These are proposed tests as of 21 December 2026. No hardware runs are claimed.

### Cited Findings

- At revision `3a01367`, [Tally](../../../sdk/conformance/README.md#contract) launches a process per action. The [suite](../../../src/lab/suite.rs#L239) runs the media command separately for S04, S05, G05, A01 and L03. A01 checks the same [480 samples](../../../src/lab/media.rs) as L03, using a different oracle. The [Rust host](../../../src/lab/suite/render.rs) compiles both shaders and draws every image layer.
- The [catalog](../../reports/EWZ%20platform%20qualification.md) supplies the runner’s rows. The [harness](../../../scripts/check_suite.py) expects 83 distinct IDs, planned Lab cases and reviewed archive digests. The [earlier media study](../Testing%20native%20EWZ%20applications/media.md) defines byte fixtures, including odd strides and stereo samples.

### Inferences

Use the IDs below as proposed subtests attached to existing rows. P0 blocks the named claim. P1 extends coverage and becomes required when advertised. Keep separate results for each physical Windows, Linux and macOS x64 and ARM64 host. Build reviewed source there from the same EWZ bytes per language. Exclude translation, emulation, Wasm, runtime-only profiles and bundled executables. Record native process identity, build flags, SDK, fixture and adapter digests. Compare each result with an independent answer and a direct local build of the same source.

- **G10.1 P0** Run a known buffer through Rust alone, then supply a language-generated buffer to Rust. Finally have the native language program create a context, upload, draw, read back and release through its advertised binding. Log the process and call owner for each stage. Require matching pixels in each path. Remove the binding’s draw call as a negative control. Only the last path should fail. Repeat this separation for audio callbacks and native widgets.
- **G05.1 / A01.1 P0** Feed an additional seeded pattern unknown at compile time. Independently vary position, alpha and signed sample order. Compare all bytes including the header in one invocation. Swap channels and round negative odd samples down in separate faulty builds. Require first differing coordinate or sample, offset, expected and actual bytes. This catches a hard-coded answer and inconsistent output across invocations.

### Gaps

Native language graphics require new reviewed fixtures. Keep subtest evidence outside the frozen catalog until the [suite packages and expectations](../../../sdk/conformance/README.md#run-the-full-platform-checklist) change together. Missing hardware or toolchains leave a cell open.

## How can the lab reject a wrong but moving image?

### Takeaway

Test deterministic frames on the actual device, then measure presentation in a separate run. A smooth, incorrectly colored image can pass the current checks.

### Cited Findings

- [G02 and G03](../../../src/lab/suite/display.rs#L93) hash a 31 × 23 grid of integer RGB averages. Swapping red and blue leaves every sample unchanged. Four screenshot requests start after 0.25, 1.90, 3.55 and 5.20 seconds. Three sufficiently varied samples with differing adjacent hashes can pass. [G04](../../../src/lab/suite/display.rs#L145) accepts three UI intervals and records counts above 33.333 ms during concurrent work.
- The [morph shader](../../../src/lab/suite/morph.frag) calls `fwidth` inside the hit branch. Khronos defines [fwidth through derivatives](https://raw.githubusercontent.com/KhronosGroup/OpenGL-Refpages/main/gl4/fwidth.xml), which [may be undefined in non-uniform control flow](https://raw.githubusercontent.com/KhronosGroup/OpenGL-Refpages/main/gl4/dFdx.xml). [Readback](https://raw.githubusercontent.com/KhronosGroup/OpenGL-Refpages/main/gl4/glReadPixels.xml) starts at the lower left. [KHR_robustness](https://raw.githubusercontent.com/KhronosGroup/OpenGL-Registry/main/extensions/KHR/KHR_robustness.txt) makes reset notification depend on context creation.
- [Windows PresentMon](https://github.com/GameTechDev/PresentMon/blob/main/README-ConsoleApplication.md) distinguishes displayed and undisplayed frames. [Wayland presentation feedback](https://raw.githubusercontent.com/wayland-mirror/wayland-protocols/main/stable/presentation-time/presentation-time.xml) reports presented or discarded commits and identifies the clock. [Apple describes variable refresh on macOS](https://developer.apple.com/videos/play/wwdc2021/10147/).

### Inferences

| Proposed ID | Fixture and passing observation |
| --- | --- |
| G01.1 / G07.1 P0 | Record adapter, driver, hardware evidence, actual GL or GLES context, shader source including [generated header](../../../src/lab/suite/render.rs#L26), compile and link logs. Break syntax and vary a stage interface type. Require failure at the right stage and no stale draw. On a linear single-sample RGBA8 target disable dithering, blending and sRGB conversion. Copy a 7 × 5 asymmetric texture with nearest sampling at texel centers. Normalize row origin and stride. Require exact RGBA. Then independently test clipping, depth order, alpha blending over black and white and resize. Use [Khronos CTS](https://github.com/KhronosGroup/VK-GL-CTS) cases to isolate driver failures. |
| G02.1 P0 | Freeze the actual time uniform at 0, 1.5, 3, 4.5 and 6 seconds. The [shader](../../../src/lab/suite/morph.frag) gives rounding radii 0.065, 0.4425, 0.82, 0.4425 and 0.065. At 3 s the ideal silhouette in shader coordinates has radius `3.15 × 0.82 / sqrt(4.7² − 0.82²) ≈ 0.55813` by ray–sphere tangency. Check center, exterior, circularity and aspect at wide and tall sizes. Compare a diagnostic hit mask to independent CPU intersections and production RGB to reviewed references. Check return to the initial pose. Report boundary and wire errors separately. Resolve derivative ambiguity before demanding portable edge equality. |
| G03.1 / G09.1 P0 | Isolate each [layer](../../../src/lab/suite/render.rs#L173), then composite. At 1 s the leftward shifts are 0, 2.8%, 6.1% and 11.7% of panel width. Check landmarks before and after wrap, clipping, occlusion and seams. Freeze all ridges while birds continue moving. This must fail. Decode an independently authored transparent PNG and reject oversized or truncated inputs before excessive allocation. |
| G08.1 P0 | Test an unavailable required feature, failed context creation and loss after a saved action. Record the negotiated reset strategy. Inject loss at the API boundary, then separately exercise physical sleep, display removal, scale and fullscreen transitions. Require a clear refusal or documented recovery, recreated resources, matching fresh frame and intact count. Never credit software rendering toward GPU coverage. Distinguish injected loss from an observed device reset. |
| G04.1 / U07.1 P0 | Run animation alone without readbacks, then the mixed suite and a loaded input trace. Join input ID, effective action, frame ID, submission and actual presentation in a calibrated clock domain. Preserve discarded frames, raw intervals, median, p95, p99, longest stall and missed intended deadlines by refresh mode. Inject a known blocked interval and verify detection. Use PresentMon or Wayland feedback where available. For macOS OpenGL, X11 or uncertain attribution, use a physical high-speed camera on a coded patch and synchronized input indicator. State time resolution and uncertainty. |

### Gaps

No single pixel tolerance or frame deadline follows from these sources. Establish per-format error bounds from the operation, known-good repeats and deliberate defects. Preserve first mismatch, worst error, affected area and fixture-only crops. If the instrument cannot distinguish a defect from ordinary variation, leave the result inconclusive.

## Can users operate the app and recover their session?

### Takeaway

Follow one action from physical input through the selected process to the screen, accessibility tree and reopened save. Exercise permission and device failures independently.

### Cited Findings

- [Standalone Tally](../../../src/lab/window.rs) and the [suite panel](../../../src/lab/suite/display.rs#L275) handle shortcuts separately. The suite checks keyboard ownership before dispatching shortcuts. [winit](https://docs.rs/winit/latest/winit/event/enum.Ime.html) distinguishes composition from committed text. [UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/uiauto-controlpatternsoverview), [macOS accessibility](https://developer.apple.com/library/archive/documentation/Accessibility/Conceptual/AccessibilityMacOSX/OSXAXmodel.html) and [AT-SPI](https://docs.gtk.org/atspi2/iface.Action.html) expose actionable controls.
- [WASAPI loopback](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording) can include other sessions. [Windows recovery](https://learn.microsoft.com/en-us/windows/win32/coreaudio/recovering-from-an-invalid-device-error) distinguishes default and selected endpoints. [PipeWire](https://docs.pipewire.org/page_streams.html) negotiates buffers and defines when they cease to be valid. [FFmpeg FATE](https://www.ffmpeg.org/fate.html) provides a codec regression precedent.

### Inferences

- **U01–U04 / P09 P0** Start an isolated profile at 0. Click Add, press Right, invoke Undo through accessibility, reopen, then Reset. Require 1 → 2 → 1 → 1 → 0 across visible, accessible and saved values. Check role, name, focus order, enabled state and change announcements with Narrator, VoiceOver and Orca. Type R and use arrows in the suite filter. Expect no counter action. Cancel IME preedit, then commit once. Repeat after mixed-DPI moves, zoom, reduced motion, minimize, sleep and focus loss during a press. Interrupt a save, relaunch twice and check the documented instance policy, intact committed state and absence of duplicate input or surviving children.
- **A02.1 / A03.1 P0 for audio** Stream the [stereo fixture](../Testing%20native%20EWZ%20applications/media.md) with numbered blocks and distinct low-level channel markers. Compare exact samples before conversion. On an isolated, consented route correlate captured markers to detect channel reversal, missing blocks, delay and drift over time. Record negotiated format, underruns, clipping and clock source. Measure physical output separately. Unplug a pinned device, switch defaults and deny or revoke capture. Require release of old buffers, no unintended reroute or capture, responsive controls and a clear retry or stop. Keep aggregate measurements only.
- **A04 / A05 / U05 P1** Generate a numbered clip at 30 fps with 48 kHz audio and simultaneous flash and click every 30 frames. Expect 1,600 sample frames per video frame. Verify decoded timestamps, seek, loop, pause and measured output skew. Log hardware decode separately. Test camera and picker cancellation, denial and close with synthetic content. Require capture indicators to clear, resources to reopen and no retained recording.

### Gaps

A captured mix leaves speaker behavior unverified. A missing accessibility service or denied test permission leaves the success path untested. Keep real device checks opt-in under the [catalog’s isolation rules](../../reports/EWZ%20platform%20qualification.md).

## When should a performance change block release?

### Takeaway

Block reproducible correctness failures immediately. Judge performance against an agreed workload budget and measured uncertainty on the same machine.

### Cited Findings

- [Google Benchmark](https://google.github.io/benchmark/user_guide.html) documents warm-up, repetitions and randomized interleaving. [Windows private commit and working set](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex), [Linux smaps_rollup](https://docs.kernel.org/filesystems/proc.html) and [Apple physical footprint](https://developer.apple.com/videos/play/wwdc2022/10106/) expose different memory measures.

### Inferences

- **P08 / R07 / R08 P0** Time verification, cold local compile, cached launch, first usable frame and steady interaction separately. Compare the candidate with a pinned good revision and a direct build on the same host. Randomize paired run order. Separate compiler, launcher and app CPU and memory. Record concurrent peaks, settled memory, GPU allocations, handles, threads, queue depth, power source and throttling. Avoid summing peaks from different times.
- Repeat open → resize → play → cancel → close to quiescence. Track remaining resources and growth per cycle after warm-up. Retain allocation evidence for sustained growth. Seed a leaked texture and a slow callback to test sensitivity. Fail confirmed leaks, hangs, stale callbacks and lost work.
- Estimate noise with repeated baseline-versus-baseline runs. Before testing a candidate, fix the workload, repetition plan, acceptable degradation and confidence method. Compare paired changes across independent runs. Block a confirmed breach, accept a bound wholly within budget, and repeat ambiguous results. Archive raw traces and environment changes. Keep unbudgeted measurements descriptive.

### Gaps

The [catalog](../../reports/EWZ%20platform%20qualification.md) calls for agreed limits. The team still needs target-specific budgets and reference runs. The current 33.333 ms counter provides no release threshold.
