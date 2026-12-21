# Graphics, input and sound in native EWZ apps

## What does an identical Tally window prove?

**Takeaway**

The language should produce a result that a test can inspect before the window draws it. Then test the window against that result. Otherwise a shared rendering mistake can make every language look equally correct. [Tally contract](../../../sdk/conformance/README.md) · [Window implementation](../../../src/lab/window.rs)

**Cited findings**

- The [Tally window](../../../src/lab/window.rs) uses one Rust renderer. It sends a counter event to the selected [language implementation](../../../sdk/conformance/) and displays the returned count. The [lab](../../../src/lab.rs) also checks the event response independently of the desktop.
- The [Linux window check](../../../scripts/check_lab_window.py) starts a separate Xvfb display, compares images after Right, Left and R, checks that the two states differ and verifies a clean exit with Escape. It compares all languages against each other on that display. The screenshot hash alone does not establish that the visible number was correct.
- The [media check under verification](../../../src/lab/media.rs) writes a 1,999-byte truncated input first. Each language must exit with status 2 and leave no output. It then supplies 2,000 bytes for the same language to process, compares the full result with the Rust reference and reports the first differing byte. The [Python implementation](../../../tests/apps/python/src/main.py) demonstrates the file boundary. These are source-level requirements. Actual pass results belong in the test report.
- The [binary fixture](../../../src/lab/media.rs) reserves bytes 0–15 for the UTF-8 bytes of `Wiz Å雪🧭` followed by zero padding. Bytes 16–1,039 hold 16 × 16 RGBA pixels in row order, using every possible alpha value exactly once. Bytes 1,040–1,999 hold 480 signed 16-bit little-endian mono samples, equivalent to 10 ms at 48 kHz. Preserving the prefix tests byte transport. It does not test text shaping or Unicode editing.
- The earlier [native execution study](../../reports/Native%20execution%20for%20ExeWiz.md) treats the package contents, compiler output and host execution as separate claims. It discusses source-only builds for Windows, Linux and macOS on x64 and ARM64.

**Inferences**

Use the following proposed checks for each binding. Keep them independent so a failure points to the right owner.

| Stage | Test stimulus | Required observation |
| --- | --- | --- |
| Language | Pass known state and a fixed event sequence to the compiled process without opening a window. | Match predetermined state, error code and any returned pixel or audio buffers. Include an invalid event. |
| Binding | Submit a buffer with a nontrivial stride and a sentinel after the last row. Submit a truncated buffer separately. | Check length, dimensions, format, ownership and row order. Reject the short read cleanly. The sentinel stays unchanged. |
| Renderer | Feed a known-good result directly into the shared host. | An independent expected frame or semantic assertion catches a renderer bug shared by all bindings. |
| End to end | Click Add, inspect the displayed and accessible values, close, reopen and undo. | One input commits one transition. Screen, SDK save and reopened state agree. |
| Negative control | Deliberately swap red and blue in test data, mute the left channel or report the wrong count. | Each fault must trip its own check even if every language returns the same wrong answer. |

For a failure, keep the target OS and CPU, package digest, language and compiler versions, backend, input event sequence, expected and actual state, first differing byte or pixel, and a small crop or waveform from the fixture. Never include a screenshot or recording of unrelated user activity. [Lab isolation precedent](../../../scripts/check_lab_window.py)

**Gaps**

A passing virtual display run cannot establish physical display quality, accessibility, independent native widget implementations or speaker output. Record an unavailable device as untested. The exercises below are test proposals unless a separate run record says otherwise.

## Which image and animation results should match exactly?

**Takeaway**

Compare raw image data exactly when the test defines its encoding and rounding. Compare the displayed result in a documented color space, at a known scale, with a separate check for text and control geometry. [PNG specification](https://www.w3.org/TR/png-3/) · [Compositing](https://www.w3.org/TR/compositing-1/)

**Cited findings**

- PNG stores color separately from opacity. An sRGB chunk declares the color space. A decoder can hand off a buffer in a different representation for rendering. The file format and the application's buffer contract must be distinguished. [PNG, alpha representation and sRGB](https://www.w3.org/TR/png-3/)
- Source-over compositing mixes source and backdrop according to their respective alpha values. The equations distinguish premultiplied output from straight color. [W3C compositing model](https://www.w3.org/TR/compositing-1/#simplealphacompositing)
- Windows documents per-monitor DPI changes. AppKit provides coordinate conversion to backing pixels, and GDK exposes the scale mapping surface coordinates to device pixels. [Windows DPI guidance](https://learn.microsoft.com/en-us/windows/win32/hidpi/high-dpi-desktop-application-development-on-windows) · [AppKit APIs](https://developer.apple.com/library/archive/documentation/GraphicsAnimation/Conceptual/HighResolutionOSX/APIs/APIs.html) · [GDK surface scale](https://docs.gtk.org/gdk4/method.Surface.get_scale.html)
- A Direct3D device reset or change can require recreating the device and resources. The recovery path depends on the selected graphics backend. [Microsoft device recovery](https://learn.microsoft.com/en-us/windows/uwp/gaming/handling-device-lost-scenarios)

**Inferences**

1. **Raster fixture.** Start with asymmetric corner colors, an odd row width, a checkerboard and alpha values 0, 1, 127, 128, 254 and 255. Declare top-left origin, row stride, channel order, color space and straight or premultiplied alpha. Compare the visible bytes of every row. Report the first mismatching coordinate and channel. Padding bytes are outside the picture.
2. **Arithmetic fixture.** The [reference fixture](../../../src/lab/media.rs) defines the integer result as `floor((channel × alpha + 127) / 255)`. For pixel index 128, straight RGBA `(0, 136, 127, 128)` becomes `(0, 68, 64, 128)` at byte 528. This tests integer conversion. Test display compositing separately with an explicitly chosen working color space and known black and white backdrops.
3. **Image codecs.** Decode an independent known-good PNG containing transparency and a color profile. Compare the declared decoded samples. Re-encode and decode again. Compare pixels after normalizing the representation, since multiple byte streams can represent the same samples. Reject truncated files and excessive dimensions before allocating the full image. Test lossy codecs with a separately calibrated reference.
4. **Actual window.** Fix fonts, locale, theme, scale, OS, driver and renderer for exact screenshot tests. On different systems compare label text, order, visibility, alignment and hit regions. Compare stable color patches separately from edges, antialiased glyphs and shadows. For an integer reference allow zero mismatches. For GPU output, record maximum absolute channel error, its location and the percentage of pixels above threshold. Calibrate per backend on repeated known-good runs and inject defects before adopting a tolerance. A global average can hide a missing small icon.
5. **Animation.** Drive fixed simulation ticks with a test clock. Compare object positions and state at ticks 0, 1, 30 and 60. Repeat with delayed and grouped frame callbacks. On real devices measure actual frame intervals, missed presentation deadlines and recovery after minimize, resize, sleep and resume. Test reduced motion by disabling optional movement while keeping the final state reachable. [WCAG motion guidance as a design reference](https://www.w3.org/TR/WCAG22/#animation-from-interactions)
6. **Graphics recovery.** Run each supported accelerated backend and an explicitly requested software path. Record which backend actually rendered. Simulate an unavailable adapter, device loss and texture recreation through the backend's test hooks. Preserve app state, then present a fresh frame, fall back as documented or return a clear unsupported-device error. Count a fallback separately from accelerated success.

**Gaps**

No single pixel tolerance, frame budget or GPU performance target follows from these sources. The team needs real reference captures per backend and monitor profile. A virtual display cannot validate HDR presentation, physical refresh, tearing or mixed-monitor transitions.

## How should controls and input be checked?

**Takeaway**

Test raw input, application actions and accessibility independently. One action should have the same visible and saved result whether a user clicks, presses a key or invokes an accessible control. [Windows UI Automation](https://learn.microsoft.com/en-us/windows/win32/winauto/ui-automation-specification) · [AppKit accessibility](https://developer.apple.com/library/archive/documentation/Accessibility/Conceptual/AccessibilityMacOSX/OSXAXmodel.html) · [Linux AT-SPI](https://docs.gtk.org/atspi2/class.Accessible.html)

**Cited findings**

- Windows UI Automation exposes element properties and actions such as Invoke. AppKit describes accessibility properties, actions and notifications for custom controls. AT-SPI exposes names, roles, state and interfaces for accessible objects. [UI Automation specification](https://learn.microsoft.com/en-us/windows/win32/winauto/ui-automation-specification) · [macOS accessibility model](https://developer.apple.com/library/archive/documentation/Accessibility/Conceptual/AccessibilityMacOSX/OSXAXmodel.html) · [AT-SPI Accessible](https://docs.gtk.org/atspi2/class.Accessible.html)
- Keyboard events and text input serve different purposes. A user-perceived character can consist of multiple Unicode code points. [Win32 keyboard input](https://learn.microsoft.com/en-us/windows/win32/learnwin32/keyboard-input) · [Unicode text segmentation](https://www.unicode.org/reports/tr29/)
- Keyboard operation and visible focus are explicit WCAG criteria for web content. They also provide useful design checks for the native app. [Keyboard access](https://www.w3.org/TR/WCAG22/#keyboard) · [Visible focus](https://www.w3.org/TR/WCAG22/#focus-visible)

**Inferences**

- Test mouse, keyboard and accessibility activation on every target. Verify focus traversal in both directions, Enter or Space on the focused button, Escape, held keys, modifier combinations, loss of focus during a press and a release outside the control. Define repeat and cancellation behavior before comparing traces.
- Check normal and minimum window sizes, large text, light and dark themes and supported 100%, 125%, 150% and 200% scales. Move between monitors. Test the center and just outside each button after each change. No clipped label, inaccessible action or displaced hit area should pass.
- Inspect the accessible name, role, enabled state, focus, current count and change notification. Activate through UI Automation, macOS accessibility and AT-SPI. Pair these checks with keyboard-only and screen-reader sessions using Narrator, VoiceOver and Orca respectively. A drawn label alone is insufficient evidence.
- Add a small editable text fixture for committed text, canceled composition, paste, combining accents, emoji sequences, right-to-left input and missing-font fallback. Check saved Unicode and cursor behavior. Do not equate physical keystrokes with committed characters. Run touch, stylus and gamepad cases only when that capability is advertised.

**Gaps**

The counter's shortcut test does not cover a text editor, assistive technology or physical pointing devices. Report each tested desktop session, including X11 and Wayland where supported. Accessibility inspection may require a dedicated account with the appropriate platform permissions.

## What proves that sound works?

**Takeaway**

Test samples in memory, then the audio stream, then the physical output. Passing the first step establishes the waveform a program produced. A stream capture observes what the OS received at that point in the route. Physical playback needs separate evidence. [PCM format](https://learn.microsoft.com/en-us/windows/win32/api/mmeapi/ns-mmeapi-waveformatex) · [WASAPI loopback](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording)

**Cited findings**

- PCM block alignment depends on channel count and sample width. The byte rate is the frame rate times the block alignment. [WAVEFORMATEX](https://learn.microsoft.com/en-us/windows/win32/api/mmeapi/ns-mmeapi-waveformatex)
- PortAudio warns against unpredictable work such as memory allocation, file access and locking inside a real-time callback. PipeWire documents buffer negotiation, processing and returning buffers for reuse. [PortAudio callback guidance](https://portaudio.com/docs/v19-doxydocs/writing_a_callback.html) · [PipeWire stream lifecycle](https://docs.pipewire.org/page_streams.html)
- WASAPI can invalidate an endpoint after disconnection or reconfiguration. Recovery depends on whether the app follows the default device or uses one chosen by the user. Apple publishes an audio engine configuration change notification. [Windows device recovery](https://learn.microsoft.com/en-us/windows/win32/coreaudio/recovering-from-an-invalid-device-error) · [Apple AVAudioEngine notification](https://developer.apple.com/documentation/avfaudio/avaudioengineconfigurationchangenotification)
- Windows loopback can capture a render endpoint's stream. An endpoint mix can contain unrelated applications. [WASAPI loopback](https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording)
- The [current mono fixture](../../../src/lab/media.rs) requires halving the amplitude and truncating toward zero. The first four inputs are −32,768, 32,767, −1 and 1. They must produce −16,384, 16,383, 0 and 0. An arithmetic right shift that rounds −1 down to −1 would fail this test.

**Inferences**

The following proposed cases extend the mono fixture.

| Test | Proposed acceptance rule |
| --- | --- |
| Exact PCM | Generate signed 16-bit little-endian stereo at 48,000 frames per second for 100 ms. Expect 4,800 frames and 19,200 bytes. Include silence, left-only and right-only impulses at different frames, a fixed integer triangle wave and boundary values. Compare frame and channel samples exactly. |
| Mixing | Define gain rounding and saturation. Check positive and negative sums beyond the 16-bit range clamp to 32,767 and −32,768. Check silence, polarity and one muted channel. Keep extreme fixtures offline. |
| Streaming | Repeat with varied block sizes including 1, 127, 256 and 511 frames and a final partial block. For identical input and format the resulting sequence must be uninterrupted. Record underruns, overruns and missed callbacks. Keep process launches and compilation out of the callback. |
| Resampling | Convert a known signal between 44.1 and 48 kHz. Account for declared filter delay. Compare duration, channel order, peak level, RMS error, dominant frequency and discontinuities against a chosen reference. Require no NaN or infinity. Calibrate tolerances per conversion path. |
| Routing | In an isolated test session use a virtual sink and capture only fixture audio. Unplug, switch defaults, change format, suspend, resume and start with no device. Expect a documented recovery or explicit error, a still-responsive window and no unintended playback. |
| Physical QA | With an opt-in low-volume signal, verify channel placement, audible glitches and device switching on actual outputs. For measured latency, compare a known timestamped impulse to its recorded return through a controlled hardware loopback. Report the measured path and its delay separately from application processing time. |

**Gaps**

The shared Tally window does not establish speaker playback. Device, driver, route and buffer sizes can change the result. Keep sample generation, stream delivery, audible playback and measured end-to-end delay as distinct status fields. No universal amplitude error or latency threshold is supported by this evidence.
