# Orbit Lab desktop

Use a C++17 compiler and CMake 3.22 or later. The first configure downloads raylib 6.2 and checks the archive against the SHA-256 digest in CMakeLists.txt. For an offline build, pass `-DFETCHCONTENT_SOURCE_DIR_RAYLIB=/path/to/raylib-6.2` with a verified source checkout.

Use Visual Studio 2022 with Desktop development with C++ on Windows, or Xcode command line tools on macOS. On Debian or Ubuntu, install `build-essential cmake libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev libgl1-mesa-dev`. A desktop OpenGL 3.3 context is required.

Run these commands from the directory containing `desktop` and `core`.

```sh
cmake -S desktop -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release --parallel
ctest --test-dir build -C Release --output-on-failure
./build/orbit
./build/orbit --check --report result.json
```

On Windows use `./build/orbit.exe`. Move the executable and the adjacent `assets` directory together. Change `assets/limit.txt` to set the maximum between 1 and 999. Right adds, Left undoes, R resets, T runs the checks and Escape closes the window.

The app draws a rotating mesh and a moving PNG. **Run all tests** checks the shared model, measures at least six seconds of frame intervals and compares three readbacks of each animation panel. The window targets 60 FPS. The report records setup separately and includes the actual renderer, frame intervals in milliseconds and per-check results. Software OpenGL can run these checks. A driver name alone cannot establish physical GPU coverage.

`--check` opens the same window, starts the checks and exits with a nonzero status on failure or interruption. `--report` writes JSON to the given path when the window closes. The app does not use a sound device or make network requests.
