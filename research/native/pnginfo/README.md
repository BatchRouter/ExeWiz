# Building a separate PNG inspector

PNGInfo reads a PNG from standard input and reports its width, height and count of pixels with alpha below 255. Its source lives outside ExeWiz. The compiler adapter takes an ordinary single Go source file and has no built-in copy of this app.

Use a development checkout, a native Go toolchain and a new output path. Review [main.go](main.go) before building. Run these commands from the ExeWiz repository root on Linux or macOS. On Windows append `.exe` to both binary names and use a shell with binary redirection.

```sh
cargo build --locked --no-default-features --bin ewiz
target/debug/ewiz lab pack-go research/native/pnginfo/main.go PNGInfo.ewz
target/debug/ewiz lab compile-go PNGInfo.ewz --sha256 d0000e4dc9c1f204c8d8a4eaa46771b391051796a685d6f1ea717253178703b6 PNGInfo
./PNGInfo < picture.png
```

The example package is 1,350 bytes and contains a fixed manifest plus UTF-8 Go source. A new app needs its own review and digest. The compiler checks the complete archive against a canonical encoding, writes the source into a temporary project and calls the local Go compiler with cgo, module downloads and automatic toolchain downloads disabled. It checks the result's executable header and CPU and refuses to replace an existing output. Compilation never launches the result. Regular file opening, Tally checks and `ewiz exec` still reject this profile.

This experiment assumes trusted developer input. A digest only identifies bytes. It cannot establish who wrote them or what they do. The compiler runs with the developer's permissions. There is no system sandbox, offline toolchain installation, update service or desktop registration for this profile.

Run `python3 scripts/check_source_go.py target/debug/ewiz` for the [comparison test](../../../scripts/check_source_go.py). It generates a three-pixel RGBA image with two nonopaque pixels. It compares a direct Go build and the EWZ build against an independent expected answer. Empty input, a truncated PNG and non-image bytes must exit 2 with diagnostics only on stderr. The test also checks package contents, digest enforcement and overwrite refusal.

## Language version check

The experimental adapter fixes the Go language version at 1.21. Both the direct comparison and the EWZ build compile the package directory with `go build .` inside a temporary module. The test stores three closures over the same loop variable, then calls them after the loop finishes. Go 1.21 semantics produce `3 3 3`. The [Go 1.22 change to iteration variables](https://go.dev/doc/go1.22#language) produces `0 1 2` when the new language rules apply.

With Go 1.27.0 on Linux x64, selecting `main.go` explicitly produced `0 1 2` even with the test module present. Running a direct and a packaged build the same way would have hidden that difference. Both paths now have to produce the independent expected answer. The compiler version and the language version belong in separate fields in a future source profile.
