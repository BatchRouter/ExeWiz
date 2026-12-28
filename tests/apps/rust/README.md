# Rust Tally

This project implements the counter, media transform and loopback HTTP client for the ExeWiz platform tests. Copy the whole folder to build it on its own. The SDK helper is included. The ExeWiz host supplies the window, shader and test coordinator.

## Build and test

Use Rust 2021 and Python 3 for the test driver. Run these commands from this folder on Linux. On Windows use the appropriate developer shell and executable suffix.

```sh
cargo build --release --offline
python3 tests/verify.py target/release/tally
```

The test driver starts the app in a temporary folder. It checks [the counter cases](tests/cases.json), changes the maximum to 7, then removes the asset and expects exit code 2 with no output. It leaves the original settings intact.

## Project files

* [Entry point](src/main.rs) handles commands, the SDK save path and the loopback HTTP probe.
* [Counter](src/counter.rs) reads [the maximum](assets/counter/limit.txt) at runtime.
* [Media transform](src/media.rs) processes a binary frame of UTF-8 text, RGBA pixels and little-endian PCM samples.
* [Test driver](tests/verify.py) exercises the built program independently of ExeWiz.

The reviewed packages are `Tally-rust.ewz` and `Suite-rust.ewz`. Editing the working tree does not change installed EWZ files. Rebuild the development launcher, inspect the package changes and review the new checksums before running the revised lab.
