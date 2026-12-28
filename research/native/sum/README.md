# Five native compilers, one command-line contract

Sum reads signed decimal integers from standard input or one relative file path. It prints the sum and exits 0. Bad input prints `invalid` on standard error and exits 2. A package carries one source file and its manifest. Each host compiles that same input for its own CPU.

The implementations are independent programs. None of their source is embedded in the ExeWiz launcher. They use the local toolchains from the Tally lab. These packages have no desktop entry, precompiled app, interpreter or WebAssembly payload.

## Try it with Rust

Use a development checkout with a native Rust compiler and linker. Review [main.rs](main.rs) and the [compiler adapter](../../../src/lab/source.rs) first. Use a fresh output directory. The following example runs from the repository root in a Unix shell.

```sh
cargo build --locked --bin ewiz
ewiz=target/debug/ewiz
mkdir sum-example
"$ewiz" lab pack-source research/native/sum/main.rs sum-example/Sum.ewz
digest=aef35ef30f661148d52117b03cdd96a3b435f899a78d0f023d82bd8fa80a7333
"$ewiz" lab compile-source sum-example/Sum.ewz --sha256 "$digest" sum-example/sum
printf '2 -5 9\n' | sum-example/sum
printf '2 -5 9\n' | "$ewiz" lab run-source sum-example/Sum.ewz --sha256 "$digest"
```

Both commands should print `6`. To test file arguments, create a file named `values 1.txt` in your working directory and append `-- "values 1.txt"` to the last command. The source runner preserves the calling directory and passes arguments directly to the new child. It rebuilds in a fresh temporary directory each time. The compile-only command refuses to overwrite an existing program.

## What must be trusted

Use only reviewed code, tools and inputs. **There is no sandbox in these commands.** Both the compiler and the resulting program run with your permissions. Source code may read files at compile time. Matching a SHA-256 digest establishes which bytes were selected. It gives no assurance about authorship or safety. A checksum supplied with an untrusted download is insufficient. Neither double-click nor ordinary `ewiz exec --yes` opts into this source profile.

The adapter accepts at most 256 KiB for the whole archive. It normalizes CRLF to LF and reconstructs the exact canonical ZIP before invoking a compiler. The launcher selects its own compiler, arguments and entry name. The archive cannot specify a shell command. It accepts a single UTF-8 entry and provides no dependency resolver. It validates the native executable format and CPU before publishing an output or running the child. Compiler failures retain up to 64 KiB of diagnostics.

## An offline C# build

The [C# program](main.cs) implements the same signed integer contract. Its 1,785-byte EWZ contains `main.cs` and a manifest. The launcher writes the [fixed project file](../../../sdk/conformance/Tally.csproj) into a fresh directory as `app.csproj`. It selects the .NET 10 Native AOT toolchain and points NuGet at an empty local feed. An application cannot supply a project, build targets or a package feed through this format.

On Linux x64 we used SDK 10.0.405, the 10.0.16 Native AOT packs and GCC 13. The [isolated check](offline-csharp.sh) mounted the SDK and NuGet package cache read-only under Bubblewrap, with a new home and no external network interface. An earlier run stalled while NuGet was starting in a namespace with no account records. The working fixture supplies a single temporary user and group. No host account file is needed.

| Observation | Result on Linux x64 |
| --- | --- |
| Direct publish and EWZ compilation | Both emitted native x86-64 ELF executables. The EWZ build was 1,324,592 bytes. |
| Standard input, paths, boundaries and malformed bytes | All 25 cases passed for each executable, including exact stdout, stderr and exit status. |
| Foreground source runner | All three checks passed, covering stdin, a filename with shell punctuation and an error. |
| Rejected source | A bad digest stopped the build. A syntax error named `main.cs` and left no executable. |
| Output identity | The [executable hashes](csharp-linux-x64.json) differ. We have no reproducible binary result for C#. |

We also compiled the same source package with the optimized Linux launcher and ran its output in a second isolated environment without the SDK or a `dotnet` executable. It read `2 -5 9` and printed `6`. The ELF dependency list named `libm.so.6`, `libc.so.6` and `ld-linux-x86-64.so.2`. This checks the small Sum program on this host. Other C# programs may require additional native libraries.

In a separate missing-cache check, an empty `NUGET_PACKAGES` directory produced NU1101 for the missing compiler pack. ExeWiz returned an error and left no output file. The compiler packs still need separate provisioning. See Microsoft's [Native AOT prerequisites and limitations](https://learn.microsoft.com/en-us/dotnet/core/deploying/native-aot/) and [NuGet cache documentation](https://learn.microsoft.com/en-us/nuget/consume-packages/managing-the-global-packages-and-cache-folders).

To repeat the experiment, preinstall the native build tools, .NET 10 SDK and matching Native AOT packs. Use a development build of ExeWiz. Run from the repository root with a new destination directory.

```sh
ewiz=target/debug/ewiz
mkdir csharp-example
"$ewiz" lab pack-source research/native/sum/main.cs csharp-example/Sum.ewz
digest=351eb2ea5da7cedafd462a0368c2aebe76b09ef8dd600386f2a42c02f71b6eb8
printf '2 -5 9\n' | "$ewiz" lab run-source csharp-example/Sum.ewz --sha256 "$digest"
bash research/native/sum/offline-csharp.sh "$ewiz" > csharp-example/result.json
```

The foreground command should print `6`. The [test driver](../../../scripts/check_source.py) also accepts `--profile csharp` or `--profile all` outside Bubblewrap. The hosted comparison requests all five languages after the Tally checks provision the native packs. Pass `--include-csharp` to the [collector](../../../scripts/collect_source_reports.py) for those runs. It requires the five source digests and complete coverage on all six hosts. Earlier results below cover the original four languages.

## Five programs on six hosts

[Run 50885744972](https://github.com/BatchRouter/ExeWiz/actions/runs/50885744972) compiled the same five source packages on Linux, macOS and Windows. Each language had a single package digest across all six hosts. The [30 comparisons](../../results/7cd31c7-sum.json) cover Rust, C, C++, Go and C#. All passed the input and error checks. Each comparison tests the direct build and the EWZ build separately.

| C# host | EWZ-built executable in bytes | Cases per binary | Foreground runs |
| --- | ---: | --- | --- |
| darwin/amd64 | 1,316,736 | 25 of 25 | 3 of 3 |
| darwin/arm64 | 1,285,440 | 25 of 25 | 3 of 3 |
| linux/amd64 | 1,324,592 | 25 of 25 | 3 of 3 |
| linux/arm64 | 1,385,872 | 25 of 25 | 3 of 3 |
| windows/amd64 | 1,136,128 | 25 of 25 | 3 of 3 |
| windows/arm64 | 1,142,784 | 25 of 25 | 3 of 3 |

The 1,785-byte C# input produced six native binaries. None matched its direct build byte for byte. Across all five languages, 14 of 30 pairs were identical. In the other 16, a Windows COFF timestamp alone could not explain the difference. Each comparison used a direct build on the same host. The next step for C# is to separate differences caused by temporary paths, build identifiers and the native linker. The evidence does not establish a cause.

This experiment tests one console program. It leaves compiler provisioning on clean machines, desktop integration and arbitrary multi-file application support open.

## Four programs on six native hosts

[Run 50850197618](https://github.com/BatchRouter/ExeWiz/actions/runs/50850197618) at `8d2514a` built the same four source archives on Linux, macOS and Windows, each on x64 and ARM64. Each archive kept one digest across all six hosts. The builds ran 1,200 input and output comparisons against expected answers (24 language and host pairs × two build paths × 25 cases) and 72 additional foreground checks. All passed. These observations repeat a small set of checks across languages and hosts.

The table compares the two executable digests **within each host**. “Same” means the native compiler and the EWZ build produced identical bytes. “Different” means the hashes differed while all tested behavior agreed.

| Host | Rust | C | C++ | Go |
| --- | --- | --- | --- | --- |
| Linux x64 | Same | Same | Same | Same |
| Linux ARM64 | Same | Same | Same | Same |
| Windows x64 | Different | Same | Different | Same |
| Windows ARM64 | Different | Same | Different | Same |
| macOS x64 | Different | Different | Different | Same |
| macOS ARM64 | Different | Different | Different | Same |

The two build paths produced identical binaries in 14 of 24 pairs. The [full comparison](../../results/8d2514a-sum.json) records the source archive, both executable hashes, executable size, counts and diagnostic check. [Reproduce the archive](../../results/README.md#check-a-combined-workflow-run) from the original reports.

### Repeat builds on Windows

[The next six-host run](../../results/08bb20b-sum.json) produced 13 byte-identical pairs out of 24. Windows x64 C was the only change in equality. The source archive retained the same digest, and the EWZ-generated image remained 154,112 bytes. All 25 cases per executable and the three foreground invocations passed. The two earlier runs recorded hashes and sizes. Those data cannot identify which bytes changed.

The [classified run at d37e6bc](../../results/d37e6bc-sum.json) matched 14 of 24 pairs. Windows x64 C matched again. Four Windows Rust and C++ pairs had differences outside the timestamp field. The six remaining mismatches came from Rust, C and C++ on macOS. No pair in this run differed solely in the COFF timestamp. The earlier Windows x64 C discrepancy remains unexplained.

The [comparison driver](../../../scripts/check_source.py) now checks whether a difference is confined to the four-byte TimeDateStamp field in the [Microsoft PE/COFF file header](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#coff-file-header-object-and-image). It reports `coff-timestamp-only` only when every other byte matches. The field name alone does not prove a clock caused the difference. Raw hashes still determine byte equality. Reports from the two earlier runs have no such classification.

The checks establish behavior for this input set. They do not identify the cause of differing binaries. For each mismatch, retain two direct builds and two EWZ builds, compare sections and linker metadata, then vary the build path and build time separately. A verified cache must include toolchain and target identity along with the source digest.

## Results on Linux x64

On 21 December 2026 the following four builds passed using rustc 1.100.1, GCC and G++ 13.3.0 and Go 1.27.0. The [machine-readable results](linux-x64.json) include both executable digests for every language and the package digests. The Go adapter preserves the original `ewz-go-lab-1` encoding and Go 1.21 module semantics. The other three use `ewz-source-lab-1` with an explicit language edition or standard.

| Source | Compiler mode | EWZ bytes | Executable bytes |
| --- | --- | ---: | ---: |
| [Rust](main.rs) | Rust 2021 | 1,341 | 4,523,104 |
| [C](main.c) | C17 | 1,767 | 16,360 |
| [C++](main.cpp) | C++17 | 1,701 | 17,080 |
| [Go](main.go) | Go 1.21, cgo disabled | 1,087 | 2,374,100 |

The [comparison driver](../../../scripts/check_source.py) used 25 cases per executable, on both the direct and the EWZ build. It checked the output, error stream and exit code against independent expected values. Four languages produced 200 observations. Three additional foreground runs per language tested piped data, a file with spaces and literal shell metacharacters, and a nonzero exit. The input rules allow only space, tab, CR and LF separators, an optional minus sign and signed 32-bit numbers. The total uses 64 bits. Tests cover both integer bounds, a sum beyond 32 bits, empty input, NUL, malformed bytes and the 4,096-byte limit.

The driver also rejected changed digests, accidental overwrites and malformed source. A syntax error had to name the original entry and leave no executable. Direct and packaged builds produced identical executable bytes for each language on this host. The same four hashes matched in a second run with a fresh home, an empty Go build cache, read-only toolchains and no outside network interface. Binary equality on other toolchains is an observation to record, not a condition for semantic correctness.

## Which libraries did Linux actually load?

The [Linux x64 measurements](linux-x64-dependencies.json) compare ELF metadata with a snapshot of executable mappings in each running child on 21 December 2026. Each live image had the expected CPU and the same SHA-256 as its [earlier packaged build](linux-x64.json). A repeat with a fresh home and no external network interface produced identical JSON.

| Program | Direct ELF dependencies | Other executable files observed |
| --- | --- | --- |
| Rust | Linux loader, libc, libgcc_s | None |
| C | libc | Linux loader |
| C++ | libc, libgcc_s, libstdc++ | Linux loader and libm |
| Go | None | None |

For C++, the runtime mapped `libstdc++.so.6.0.33` for the requested `libstdc++.so.6`. A dependency check that reads only the top-level ELF entries misses the math library. Go used the standard library with cgo disabled. Other applications, compiler flags or targets can produce different requirements.

The [Linux inspection script](../../../scripts/inspect_source_linux.py) rebuilds the four pinned inputs. It uses `readelf` to read the interpreter and dynamic section. It keeps standard input open, hashes the running executable through procfs and records the file names of executable mappings for that child only. It then supplies three integers and checks both streams and the exit code. This is one snapshot during startup. Libraries loaded later or mapped without executable permission may be absent. The recorded tool versions describe the commands on PATH, including the available linker. They do not prove which internal linker each compiler used.

To repeat this measurement on Linux, use the physical launcher binary and install GNU binutils. The second command uses the same isolated environment as the comparison below.

```sh
python3 -B scripts/inspect_source_linux.py target/debug/ewiz > dependencies.json
bash research/native/sum/offline.sh target/debug/ewiz --dependencies > isolated.json
diff -u dependencies.json isolated.json
```

## Reproduce the comparison

Run the following from the repository root. The [isolated check](offline.sh) needs Bubblewrap on a merged-/usr Linux machine with the toolchains already available. It does not install compilers. The [six-host workflow](../../../.github/workflows/native-source.yml) also runs the comparison and records independent results separately from the 83-case catalog.

```sh
python3 scripts/check_source.py target/debug/ewiz --report sum.json
bash research/native/sum/offline.sh target/debug/ewiz > sum-offline.json
```

On Windows use a native MSVC developer shell and the `.exe` suffix. Validate a new application against independent answers before extending the language profile. Project trees, third-party dependencies, signing, interactive approval, compiler distribution, resource limits and a trusted executable cache remain open.
