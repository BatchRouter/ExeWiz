# Orbit Lab desktop

Use a C++17 compiler and CMake 3.22 or later. CMake downloads raylib 6.2, SQLite 3.55.0 and Mbed TLS 3.6.8 and verifies their archive hashes. To configure offline, extract verified copies first and pass `-DFETCHCONTENT_SOURCE_DIR_ORBIT_MBEDTLS=/path/to/mbedtls-3.6.8`, `-DFETCHCONTENT_SOURCE_DIR_RAYLIB=/path/to/raylib-6.2` and `-DFETCHCONTENT_SOURCE_DIR_ORBIT_SQLITE=/path/to/sqlite-amalgamation-3550000`. The latter directory must contain `sqlite3.c` and `sqlite3.h`.

Use Visual Studio 2022 with Desktop development with C++ on Windows, or Xcode command line tools on macOS. On Debian or Ubuntu, install `build-essential cmake libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev libgl1-mesa-dev zlib1g-dev`. A desktop OpenGL 3.3 context is required for the window.

Windows builds link zlib 1.4 statically and copy its notice into `assets`. CMake verifies the source archive against the SHA-256 in `deflate.cmake`. For an offline Windows build, also pass `-DFETCHCONTENT_SOURCE_DIR_ZLIB=/path/to/zlib-1.4`. Linux and macOS use the system zlib by default. Pass `-DORBIT_BUNDLED_ZLIB=ON` to exercise the same static build on those hosts.

Run these commands from the directory containing `desktop` and `core`.

```sh
cmake -S desktop -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
ctest --test-dir build -C Release --output-on-failure
./build/orbit
```

On Windows use `./build/orbit.exe`. Move the executable, the adjacent `assets` directory and the native extension together. The library is `orbit_extension.dll` on Windows, `liborbit_extension.so` on Linux and `liborbit_extension.dylib` on macOS. Change `assets/limit.txt` to set the window's maximum between 1 and 999. Right adds, Left undoes and R resets.

Tab moves focus through Add, Undo, Reset, Export and Run all tests. Shift+Tab goes back. Use Enter or Space on the highlighted control. Mouse actions and keyboard shortcuts also move the focus ring. A press and release between frames still count. The window records up to 64 pending left-button presses in order, preserving the position of each press. It consumes one per frame, clears pending input when focus is lost and reports overflow on standard error.

Interactive windows store the tally after each change. Linux uses `$XDG_DATA_HOME/orbit-lab` or `~/.local/share/orbit-lab`. Windows uses `%LOCALAPPDATA%\Orbit Lab`. macOS uses `~/Library/Application Support/Orbit Lab`. Keep `tally.sav` and `tally.previous` together. The app reserves `tally.pending` for a write in progress. After a crash it checks the committed record and discards a recognized partial write under the profile lock. It refuses to overwrite an unexpected file, hard link or symbolic link in that slot. If another window holds the profile, the save is damaged or the directory is unavailable, the window shows **Unsaved** and keeps changes in memory. Closing this window leaves the original saved count intact. The unattended suite and command-line transforms ignore the interactive profile.

## Browse checks in a terminal

Run `./build/orbit --tui` in a terminal. Use Up and Down or `k` and `j` to move, `g` for the first case and `G` for the last. Narrow windows show one case at a time. Press `r` to start the checks that can run without a window, `c` to cancel, `e` to export the current report to the Orbit Lab folder in your home directory and `q` to quit. The desktop window runs the graphics trials. The terminal does not open your saved tally.

Set `NO_COLOR=1` for a monochrome view. If either stream is redirected or `TERM=dumb`, the command prints one line per case and exits without reading input. For example, `./build/orbit --tui > catalog.txt` saves a plain list of case IDs and titles. P06 stays pending in the app because another process has to check the terminal after it shuts down.

## Run and inspect the catalog

Select **Run all tests** or press T. To start immediately and leave the interactive window open, run `./build/orbit --watch`. After the run the app selects the first failure or the GPU result unless you already moved to another row. The background worker runs the available local checks while the window measures six seconds of animation. Checks that need another fixture or a device stay pending or blocked. Cancel with C or the Cancel button. Escape closes the window.

Select a row to compare expected and observed behavior. Navigate with the mouse wheel, Up, Down, Page Up, Page Down, Home or End. Press P to toggle the pending filter. Export or E writes a new JSON file in the `Orbit Lab` folder under your home directory.

```sh
./build/orbit --suite full --seed 42 --report catalog.json --evidence graphics
./build/orbit --suite full --case G02 --report shape.json --evidence frames
./build/orbit --suite full --case L01 --report tally.json
./build/orbit --suite full --case N07 --report https.json
./build/orbit --check --report smoke.json
```

Use `--suite full` to run the catalog or select one ID with `--case`. Single cases outside G01–G04, G07 and G10 run without a window. Exit codes are 0 for all requested checks passed, 1 for a failure, 2 for invalid arguments or report I/O errors, 3 for incomplete coverage, 4 for cancellation and 5 for a timeout. The seed is an unsigned 32-bit integer.

A graphical full run with `--evidence graphics` saves the final application framebuffer in `graphics/results.png` along with the render checks. The capture reads the application window only.

The separate `--check` command opens the window and runs four smoke checks covering the model, timing, shape and moving image. Its report records setup, the renderer and frame intervals in milliseconds. Software OpenGL can run the checks. A driver name alone cannot establish physical GPU coverage.

## Native library and C++ runtime

Run B09 and B10 with **Run all tests** or separately without opening a window.

```sh
./build/orbit --suite full --case B09 --report abi.json
./build/orbit --suite full --case B10 --report runtime.json
```

B09 opens the C library next to the executable. It compares a C caller and provider with C++ callers and providers, passes mixed integer and floating-point arguments, and checks ownership of a binary buffer. A callback runs on the calling thread and then in a separate trial on a joined worker. The program unregisters it before releasing its context.

B10 calls C++ through the library. C++ catches a test exception before returning to C. Both cleanup scopes must finish in order. The next call must return 42. A separate asynchronous task returns an owned object and the caller checks its dynamic type. CMake generates the template used for the calculation. The C++17 profile uses runtime type information and deterministic object lifetimes. It has no standard general reflection or managed garbage collector.

To test just the library and callers, configure `core/abi` instead of `desktop` in a new build directory. This small project has no graphics, database or network dependencies. Run its CTest suite in both Debug and Release configurations.

## Parallel tests

Run all tests uses up to eight background workers, limited by the logical CPUs available to the process on Linux or the CPU count reported by C++ on other hosts. Use `--jobs 1` for a serial baseline or select a limit from 1 to 8. The window, input and OpenGL stay on the main thread. A test of synchronization such as P04 still creates its own producers. A single selected case uses one scheduler worker unless it is the load test.

```sh
./build/orbit --suite full --jobs 1 --report serial.json
./build/orbit --suite full --report parallel.json
./build/orbit --suite full --case P08 --jobs 4 --report load.json
```

Compare all 83 IDs and statuses with the same seed. The `parallel` object records logical CPUs, worker count, peak overlapping CPU tasks, completed batches and elapsed background time in microseconds. The peak counts tasks in progress. The OS decides where they run. The six-second animation has its own timer.

P08 distributes 32 batches of 16,384 integers. Each batch allocates its own buffer, shuffles it from the seed, checks a recursive sum against the arithmetic series, sorts it and verifies every value. A mismatch fails the test. A correct run still reports blocked and exits with 3 until independent race and memory checks are reviewed.

After the scheduler workers join, P08 checks a queue with one slot. Four producers each submit 256 tickets. The consumer waits until all four producers are blocked. The first run delivers all 1,024 tickets. In the second run, the producer that filled the slot stops before its second submission. Its first ticket and the other 768 must still arrive exactly once. The receiver acknowledges each delivery by calling back into the queue.

The `--jobs` option controls the CPU scheduler. Both queue trials always need four producers, even with one scheduler worker. For a P08-only run, compare `parallel.elapsed_us` for the CPU batches and `parallel.queue_us` for the two queue trials. The full catalog includes other background checks in `elapsed_us`. Whole-process time includes startup, both phases and export.

Run `ctest --test-dir build -C Release -V -R '^orbit_mailbox_test$'` to repeat 100 cycles of normal delivery, producer cancellation, whole-run cancellation, consumer exceptions and wrong receipts. The test checks open resources after every drain and confirms that the next valid run succeeds.

## Frame rate

The desktop renderer runs uncapped and leaves vertical sync off by default. Motion follows elapsed time, so a higher frame rate adds samples without speeding up the animation. The counter measures application frames. The display, compositor or driver can limit how many distinct frames reach the screen. An uncapped window can use more GPU power. Close it with Escape when finished.

The full catalog and interactive JSON export include a `graphics` object once a trial finishes. Its `intervalsMs` entries are chronological. Recompute `slowFramesOver60Hz` by counting intervals longer than 1000/60 ms. This threshold is a reference budget. The renderer remains uncapped. The three pairs in `samples` describe shape and moving image readbacks.

## Check the renderer

The mesh has six subdivided faces with coincident edges. A vertex shader deforms it into a sphere and transforms the surface normals. The app compares real OpenGL readbacks with independent ray intersections and lighting calculations at both endpoints. It also renders a damaged seam and requires that control to fail. Pass `--evidence DIR` to save the cube, sphere and damaged control as PNGs. The log shows coverage and shading errors for each image.

### Image and graphics checks

- G06 encodes 256 RGBA pixels as PNG and compares every decoded byte. A damaged signature and a file cut in half must both fail to decode.
- G07 compares 96 × 64 and 128 × 96 render targets against a CPU calculation. The near cube must hide the far cube even when drawn first. The overlay checks nearest sampling, clipping and alpha over the scene, black and white. Each channel may differ by at most two byte values. Disabling clipping must cause more than 100 pixel mismatches. With `--evidence DIR`, inspect `pipeline-96.png`, `pipeline-128.png` and `unclipped-96.png`. Software OpenGL leaves the physical GPU check blocked.
- G09 compares six decoded images byte for byte, including hidden RGB at zero alpha. It checks PNG title and sRGB intent, both BMP row orders, GIF delays and transparency, and QOI color tags. It rejects 466 malformed, unsupported or oversized inputs. Run `ctest --test-dir build -R orbit_images_test` to exercise the four decoders at the 1,048,576-pixel limit and inject six incorrect pixel results.
- G10 opens a second unshared context. C++ compiles its own shaders and draws a textured triangle twice to a 7 × 5 RGBA8 target. Both readbacks must match all 140 bytes. Uploading the second pattern without drawing must leave the wrong pixels. The check deletes its objects, closes the context and verifies the original window still owns its texture.

CTest runs the two image cases without a display. Configure with `-DORBIT_GRAPHICS_TESTS=ON` to include G07 and G10 on a desktop or virtual display. CTest marks blocked cases as skipped. Each case saves its JSON report in the build directory.

## Exercise the process interface

```sh
./build/orbit --count 998 add add undo
printf 'add\nundo\nreset\n' | ./build/orbit --count 41 --stream
./build/orbit --transform fixture.bin result.bin
./build/orbit --probe-loopback 49152
```

Use `orbit --transform-stdio < input.bin > output.bin` to filter exactly one 2,000-byte record. Close the input to signal the end of the record. A missing or extra byte, wrong header or interactive terminal returns 2 with a diagnostic on stderr and no binary output. Shell redirection can overwrite an existing destination, so use a new file.

The counter accepts an initial integer from 0 to 999 and one or more actions from `add`, `undo` and `reset`. It prints the final value followed by LF. The transform consumes the 2,000-byte media fixture specified in `core/logic.hpp` and creates a new file. The probe expects a local HTTP/1.0 fixture on the specified loopback port and writes its eight-byte body to standard output. Invalid input returns 2.

With `--stream`, the counter writes its initial value, then one value per complete command. The example prints 41, 42, 41 and 0 on separate lines. Each reply is flushed immediately. Input accepts LF and CRLF. Close stdin between commands to exit normally. An unknown, oversized or unterminated command returns 2 without a reply for that command. Earlier replies remain valid.

**Run all tests** includes two desktop process checks. P01 launches the same executable with an invalid action after a valid one and checks exit 2, empty output and a preserved private save. P02 starts three groups of four counters. Each child must reply before the first command goes out. The parent interleaves updates and reads the responses in reverse order. All 48 replies and all 12 exits must match. Both checks use disposable profiles. Cancellation, unexpected output or a 15-second deadline closes the channels and reaps outstanding children. To run either check without a window, use `--suite full --case P02 --report counts.json` or substitute `P01` and a fresh path.

## Filesystem behavior

Run `./build/orbit --suite full --case S06 --report files.json` to test a private directory on the temporary filesystem. Orbit checks six reserved names through safe slot names, compares upper and lower case and tries two Unicode spellings of the same name. Both distinct files and a collision are valid when the directory entries, file identities and bytes agree. The test also checks metadata after a rename, paths longer than 260 characters, hard links, refused symlink writes and replacement while a reader holds the original file open.

Two child processes try the same file in sequence. The first must encounter a lock and the second must acquire it after release. To probe a regular file yourself, use `./build/orbit --try-lock FILE`. It opens the file read-only, tries an exclusive lock without waiting and closes the file. Exit 0 means success, 3 means contention and 1 means a file or locking error. Windows locks the first byte. POSIX desktops use a whole-file advisory lock. S06 remains blocked when link support or a process launcher is missing.

## Database recovery

Run `./build/orbit --suite full --case S10 --report storage.json` for the database and archive trial. It uses two private connections and leaves the interactive tally alone. A second writer must get `SQLITE_BUSY`. A reader must see the old record until commit. The trial rolls back schema and content together, retries from the other connection, closes both and checks the stored bytes after reopening.

The separate `orbit_database_test --hold` executable is for a process supervising a crash test. Run it in an empty temporary working directory with an open standard input pipe. It creates `orbit-writer`, commits a four-byte record, overwrites it in a new transaction and flushes dirty pages. Wait for `ready`, check that another process cannot start a write and terminate just this test process. Copy the database and journal before opening either with SQLite. The reopened database must contain schema version 2 and a single row with ID 1, codec 2 and payload `0200FF07`. Closing the pipe normally performs an orderly rollback instead.
