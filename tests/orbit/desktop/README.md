# Orbit Lab desktop

Use a C++17 compiler and CMake 3.22 or later. The first configure downloads raylib 6.2 and checks the archive against the SHA-256 digest in CMakeLists.txt. For an offline build, pass `-DFETCHCONTENT_SOURCE_DIR_RAYLIB=/path/to/raylib-6.2` with a verified source checkout.

Use Visual Studio 2022 with Desktop development with C++ on Windows, or Xcode command line tools on macOS. On Debian or Ubuntu, install `build-essential cmake libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev libgl1-mesa-dev`. A desktop OpenGL 3.3 context is required for the window.

Run these commands from the directory containing `desktop` and `core`.

```sh
cmake -S desktop -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
ctest --test-dir build -C Release --output-on-failure
./build/orbit
```

On Windows use `./build/orbit.exe`. Move the executable and the adjacent `assets` directory together. Change `assets/limit.txt` to set the window's maximum between 1 and 999. Right adds, Left undoes and R resets.

## Run and inspect the catalog

Select **Run all tests** or press T. The background worker runs the available local checks while the window measures six seconds of animation. Checks that need another fixture or a device stay pending or blocked. Cancel with C or the Cancel button. Escape closes the window.

Select a row to compare expected and observed behavior. Navigate with the mouse wheel, Up, Down, Page Up, Page Down, Home or End. Press P to toggle the pending filter. Export or E writes a new JSON file in the `Orbit Lab` folder under your home directory.

```sh
./build/orbit --suite full --seed 42 --report catalog.json
./build/orbit --suite full --case G02 --report shape.json --evidence frames
./build/orbit --suite full --case L01 --report tally.json
./build/orbit --check --report smoke.json
```

Use `--suite full` to run the catalog or select one ID with `--case`. Single cases outside G01–G04 run without a window. Exit codes are 0 for all requested checks passed, 1 for a failure, 2 for invalid arguments or report I/O errors, 3 for incomplete coverage, 4 for cancellation and 5 for a timeout. The seed is an unsigned 32-bit integer.

The separate `--check` command opens the window and runs four smoke checks covering the model, timing, shape and moving image. Its report records setup, the renderer and frame intervals in milliseconds. Software OpenGL can run the checks. A driver name alone cannot establish physical GPU coverage.

## Check the renderer

The mesh has six subdivided faces with coincident edges. A vertex shader deforms it into a sphere and transforms the surface normals. The app compares real OpenGL readbacks with independent ray intersections and lighting calculations at both endpoints. It also renders a damaged seam and requires that control to fail. Pass `--evidence DIR` to save the cube, sphere and damaged control as PNGs. The log shows coverage and shading errors for each image.

## Exercise the process interface

```sh
./build/orbit --count 998 add add undo
./build/orbit --transform fixture.bin result.bin
./build/orbit --probe-loopback 49152
```

The counter accepts an initial integer from 0 to 999 and one or more actions from `add`, `undo` and `reset`. It prints the final value followed by LF. The transform consumes the 2,000-byte media fixture specified in `core/logic.hpp` and creates a new file. The probe expects a local HTTP/1.0 fixture on the specified loopback port and writes its eight-byte body to standard output. Invalid input returns 2.
