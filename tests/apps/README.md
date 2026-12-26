# ExeWiz test projects

These are standalone command-line projects with a shared GUI inside the SDK lab. For applications that own their windows and render loops, see the [independent graphics specification](../graphics/PROMPT.md). It includes a build configuration, application modules, a local SDK helper, an asset, reference cases and a test driver. Copy one directory to develop it independently. The code lives in this repository so one revision identifies the launcher, source and checksums.

## Run the tests

[Build the language folders](../../sdk/conformance/README.md#source-projects-and-test-folders) or use the README in a project below. The package builder writes `tests/build/<language>/` and refuses to replace an earlier run. The project directory contains the sources from the package and the independent tests. Use `Suite` for the desktop test, `Tally` for the counter and `Sum` for the command-line comparison.

| Project | Execution |
| --- | --- |
| [C](c/README.md) | Native build |
| [C++](cpp/README.md) | Native build |
| [C#](csharp/README.md) | Native build |
| [Go](go/README.md) | Native build |
| [Java](java/README.md) | Native build |
| [JavaScript](js/README.md) | Local runtime |
| [Python](python/README.md) | Local runtime |
| [Rust](rust/README.md) | Native build |

## Coverage

The [SDK directory](../../sdk/README.md) records the broader language inventory. The [next test projects](planned.tsv) have a suggested toolchain and a first check. None of those suggestions count as a successful build.

The [project builder](../../scripts/build_test_apps.py) verifies the package hashes, compares the archived files to the project and checks local reports. Each project controls the counter, network response and media calculations. ExeWiz provides the shared renderer and the loopback test server. Success in the renderer cannot establish GPU support in a language library.
