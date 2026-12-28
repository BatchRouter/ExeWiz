# C# Tally

This project implements the counter, media transform and loopback HTTP client for the ExeWiz platform tests. Copy the whole folder to build it on its own. The SDK helper is included. The ExeWiz host supplies the window, shader and test coordinator.

## Build and test

Use .NET 10 SDK and Native AOT prerequisites and Python 3 for the test driver. Run these commands from this folder on Linux. On Windows use the appropriate developer shell and executable suffix.

```sh
dotnet publish Tally.csproj -c Release -o out
python3 tests/verify.py out/Tally
```

The test driver starts the app in a temporary folder. It checks [the counter cases](tests/cases.json), changes the maximum to 7, then removes the asset and expects exit code 2 with no output. It leaves the original settings intact.

## Project files

* [Entry point](src/Program.cs) handles commands, the SDK save path and the loopback HTTP probe.
* [Counter](src/App/Counter.cs) reads [the maximum](assets/counter/limit.txt) at runtime.
* [Media transform](src/App/Media.cs) processes a binary frame of UTF-8 text, RGBA pixels and little-endian PCM samples.
* [Test driver](tests/verify.py) exercises the built program independently of ExeWiz.

The reviewed packages are `Tally-csharp.ewz` and `Suite-csharp.ewz`. Editing the working tree does not change installed EWZ files. Rebuild the development launcher, inspect the package changes and review the new checksums before running the revised lab.
