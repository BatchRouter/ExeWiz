# Orbit Lab in C++

Use a C++17 compiler, Make and raylib 6.2 with OpenGL 3.3. Put raylib on the compiler's include and library search paths.

```sh
make test
make
./build/orbit
./build/orbit --check
```

Ship the executable with the adjacent `assets` directory. Edit `assets/limit.txt` before building to change the maximum (1–999). Right adds, Left undoes, R resets, T runs the checks and Escape closes the window.

The vertex shader maps a sphere mesh onto a cube and interpolates between the surfaces. Run all tests compares pixels in the two animation panels, checks the tally and motion model, and measures frame intervals across at least six seconds. The optional `--check` opens the same window and exits with a failure status on a failed check. The app does not exercise audio, network or installation.
