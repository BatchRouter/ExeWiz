# Orbit Lab in C

Build with a C17 compiler, Make and raylib 6.2 with desktop OpenGL 3.3.
Install the raylib headers and library on the compiler's search path.

```sh
make test
make
./build/orbit
./build/orbit --check
```

Keep `build/assets` beside the executable. Edit `assets/limit.txt` and rebuild to change the tally limit (1–999). Right adds, Left undoes, R resets, T starts the tests and Escape quits.

The fragment shader traces a rotating rounded box. Run all tests checks the model, two regions of the framebuffer and six seconds of frame intervals. The optional `--check` runs the same window and exits with a failure status if any check fails. The four checks cover this demo only. A software OpenGL driver can run them. No hardware audio, network or installation tests run.
