# Build an independent graphics application, then test EWZ against it

Apply this prompt separately to each language selected in the [SDK inventory](../../sdk/README.md). Work in your assigned directory in ExeWiz. Read the repo instructions, README and [83-case catalog](../../research/reports/EWZ%20platform%20qualification.md). Do not alter another project, change shared files, publish or push from a worker.

## First prove the ordinary application works

Create a self-contained, idiomatic desktop project in `tests/graphics/<key>/`. Name the application **Orbit Lab**. Treat the project as if it will ship without ExeWiz. Copy the complete directory outside this repository. A developer must be able to install the normal dependencies, build it with the language's standard tools, then start the graphical app there. Record the direct commands, compiler, host and evidence. Test from an unrelated working directory and a path containing spaces.

* Use the usual build configuration, pinned dependencies where supported, entry point, separate model and graphics modules, real assets, tests and a short README. Follow the language's normal layout. Keep build products, private paths, credentials and machine caches out of source control.
* Default launch opens the application's own window. Its code owns the clock, event loop, drawing commands, input, resource loading, application logic and measurements. Ordinary graphics libraries and engines are welcome. Use real OpenGL or an equivalent native shader API. Label software graphics and unsupported features. A CPU reference renderer is useful evidence but cannot pass a GPU shader check.
* The baseline must work without the ExeWiz executable, SDK, environment variables, repository, outer harness, custom manifest, command pipe or separate renderer. No fixture-specific code paths, language wrappers around another implementation or precomputed frame tables. No EWZ references inside the app. A normal unit test target or optional automated mode can exercise the same implementation. Direct launch must work with stdin closed.
* Do not copy a common implementation into all languages. Share behavior and test vectors. A conventional third-party library must be declared in the project's build system. A second application written in another language cannot do the work for the test project.

## Observable behavior

Open a resizable desktop window around 1120 × 760. Use a dark background, high contrast, readable type and clear spacing. Put **Orbit Lab** and a **Run all tests** button at the top. Show a large shaded 3D cube rotating and smoothly rounding into a sphere and back in a continuous six-second cycle. Beside it show the tally, a decoded image moving and reflecting at boundaries, and measured frame timing. Draw the geometry and image at runtime. Keep input responsive during test runs. Show errors instead of false passes.

* Start the tally at zero. Add, Undo and Reset work by mouse and keyboard (Right, Left, R). Clamp it between zero and a maximum loaded from a bundled settings asset, default 999. Read assets relative to the installed application or resource system. Support close and Escape. Keep user data separate from read-only assets.
* For elapsed seconds t, rotate through one full turn every six seconds. The morph fraction goes smoothly from zero at 0 s to one at 3 s and back at 6 s. Move the image across the available area using triangle waves with periods of 4 s horizontally and 3 s vertically. Avoid stretching the scene on resize.
* Run all tests measures at least one full cycle. Display frame rate, median and p95 frame interval, passed, failed and untested counts. Record renderer and execution mode when available. Compare actual rendered images from different times. Separate startup and compilation from steady-state measurements. Keep hardware audio, microphone, network beyond loopback and other permissioned actions opt-in.
* Test count bounds, reset, invalid data, a changed limit of 7, missing assets and modules, shader compile failures, timer wrap, image decoding and motion. Cover the rest of the catalog incrementally. A test must observe its result. Mark planned items, hardware dependencies and missing tools explicitly.

## Independent comparison

1. Build and run the standalone application in a clean location before the first packaging attempt. Capture the source tree digest, lockfile, toolchain versions, dependency versions, command, executable type, logs, screenshots and measurements. If a toolchain is missing, record that and stop short of a successful baseline claim.
2. Keep packaging instructions, manifests, runner integration and generated results entirely outside the project. Point the packager at the same unchanged tree. Record the digest again. Changes to make only the EWZ variant work invalidate the comparison.
3. Build from the relocated source package with the same conventional compiler and options. Check archive paths and hashes. Reject missing, duplicate or corrupted members. Compare startup, resource lookup, input, saved state, graphics, outputs, errors, exit behavior and performance under comparable conditions.
4. Record native, runtime and engine-backed results separately on Linux, Windows and macOS, each on x64 and ARM64. Inspect target machine type and dynamic dependencies. Use actual hardware before claiming GPU or audio qualification. A generated project, compilation, standalone launch, verified screen, packaged launch and release are distinct milestones.

Return the project paths, reproducible direct commands and observed results. Report each missing prerequisite and any design compromise. Never infer a pass from another language or from an existing shared-renderer test.
