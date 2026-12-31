# Make a smaller installer with ZipWiz

Choose **ZipWiz** when download size matters and everyone opening the file can use a compatible launcher. Choose **Standard** for the fastest build. Shared files and larger games use ExeWiz 0.4 or later regardless of compression. Both choices work with portable apps and installers, with either `.ewz` or `.ewiz`. Recipients need only ExeWiz. The launcher includes its own decoder.

## Try it on your project

From the root of an ExeWiz source checkout, run these commands to build the same installer twice. The sample in `examples/Orbit` comes with the source. Use `ewiz` on your PATH or substitute the full path to your kit executable. Choose fresh output filenames.

```sh
ewiz quick examples/Orbit --install -o Original.ewz --test
ewiz quick examples/Orbit --install -o Compact.ewz --compression zipwiz --test
```

For a project with an existing [recipe](packaging.md#recipe-reference), use the same option with `pack`. The recipe controls the opening action. Add `--sign` to use your publisher key.

```sh
ewiz pack recipe.json -o Release.ewz --compression zipwiz --test
ewiz test Release.ewz --json
```

- In the desktop **Pack** screen, select **Try ZipWiz compression** before creating the file.
- In the terminal editor, move to **ZipWiz compression** below **Output file**. Press **Enter** or **Space**, then **B**. Read the result in the test report.
- In a build pipeline, specify `--compression zipwiz` every time you want this comparison. Omitting the flag is equivalent to `--compression standard`. This choice stays outside the recipe.

The result reports the final byte count and how much you saved. If the second file would be the same size or larger, ExeWiz keeps the standard file. This is normal for small games, movies, music and archives. A build or verification error still stops the build. Check the exit status before publishing a package.

## Measured example

The [six-build ZipWiz 0.3.6 example](packaging.md#reproduce-the-zipwiz-fixture) contains 110 files across all six CPU and OS combinations. The figures below come from the same unsigned install recipe built on Windows x64 with ExeWiz 0.3.0.

| Build | Final bytes | Difference from standard |
|---|---:|---:|
| Standard | 70,936,447 | Baseline |
| ZipWiz | 61,712,954 | 9,223,493 bytes smaller (13.0%) |

The standard file matched the previous ExeWiz 0.2 builder byte for byte. The smaller file staged the same 110 files. These figures measure download size. Both versions extract the original files, so the app needs the same working space. The benefit varies by application.

The [HelloWiz C# sample](dotnet.md#optional-publish-helper) gave a second measurement. Its six self-contained .NET 10 builds included 772 files. The unsigned installer went from 208,263,832 bytes to 190,047,122 bytes, a saving of 18,216,710 bytes (8.7%). Much of this download is the runtime for six platforms. SDK versions, debug symbols and dependencies can change the result.

### Sharing files in ExeWiz 0.4

With the same 110-file recipe, the 0.4 builder stored identical platform assets once. Standard output was 61,206,166 bytes. With ZipWiz enabled it was 52,924,040 bytes. That is a 25.4% reduction from the original 70,936,447 bytes. All six targets staged successfully. The ZipWiz report shows the additional 13.5% saved relative to the already shared standard file.

## Trade-offs and limits

ExeWiz first builds a complete standard package. For payload files of at least 4 KiB, the builder tries the [ZipWiz 0.3.6](https://github.com/BatchRouter/ZipWiz/tree/c41ae4f9ee885712022229186eebfcd24fe8ca02) Zstandard stream writer at level 15. It can keep ordinary Deflate for one file and choose Zstandard for another. It compares final package sizes, including signatures and metadata. No extra software runs on the recipient's machine to unpack a ZipWiz stream.

Allow extra build time and free space in the output directory. The builder may hold two full packages plus a raw and compressed copy of the largest file while comparing the two. The standard package must already fit the [format limits](../ARCHITECTURE.md#package-contract). Publishers can reduce both build time and download size by leaving out unnecessary symbols, tests and caches. Keep required shared libraries and license notices.

**Updating existing installations.** Read the minimum launcher version in the build report. Format 2 adds compression support in ExeWiz 0.3. Format 3 adds shared files, large packages and Lua or WASI commands in ExeWiz 0.4. Upgrade the launcher before moving a [signed update source](updates.md) to a newer format. Renaming a file does not convert it.

The [format guide](../ARCHITECTURE.md#package-contract) describes verification. Always test your final signed package after changing any part of the build. `ewiz test` checks every target without running its software. Test launches separately on the intended machines.
