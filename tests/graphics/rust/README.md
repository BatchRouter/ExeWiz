# Orbit Lab in Rust

Use stable Rust with Cargo and a desktop OpenGL 3.3 driver. On Linux, eframe needs the usual X11 or Wayland development libraries.

```sh
cargo test --locked
cargo run --locked
cargo run --locked -- --check
```

Cargo embeds the PNG, GLSL and settings. Edit `assets/limit.txt` before rebuilding to change the maximum (1–999). Right adds, Left undoes, R resets, T starts the tests and Escape closes the window.

The app uses eframe and glow to draw a rounded box with a fragment shader. Run all tests checks model behavior, captures three frames to compare the shape and moving image, and measures at least six seconds of intervals. The optional `--check` opens the same window and returns a failure status on a failed check. Software OpenGL can run these tests. They do not cover audio, network or installation.
