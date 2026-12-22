# Orbit Lab in Go

Use Go 1.22 or later with cgo, a C compiler and raylib 6.2 with OpenGL 3.3. Put raylib on the compiler and loader search paths. The Go program calls raylib directly on the locked main OS thread.

```sh
go test ./...
go build -o build/orbit .
./build/orbit
./build/orbit --check
```

Go embeds the PNG, shader and settings into the executable. Edit `assets/limit.txt` before building to change the maximum (1–999). Right adds, Left undoes, R resets, T starts the tests and Escape closes the window.

The fragment shader traces a rotating rounded box. Run all tests checks the model, geometry and moving image, then reports intervals over six seconds. The optional `--check` opens the same window and exits with a failure status on a failed check. Software OpenGL can run these tests. Audio, network and installation remain outside their scope.
