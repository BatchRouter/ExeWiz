# What 136 releases tell us about EWZ compatibility

21 December 2026 · [Per-release measurements](../results/installer-matrix.tsv) · [Native compiler experiments](../results/README.md)

A single EWZ can deliver the builds a publisher already provides. It cannot supply a missing OS build. Across 20 Wiz projects, 22 archived or current native releases supplied only Windows x64 builds. Installing an EWZ that contains native executables also says nothing about whether a compiler can build the application from source on a new machine.

## What we measured

The [GitHub release snapshot](https://github.com/BatchRouter/CoreWiz/blob/63d93a562f319f53b9adf9671e77a3d4fd9b09b8/docs/ewz-coverage.md) contained 136 public tags including 25 previews. Only three had a matching setup attachment. We preserved those files and built 133 unsigned candidates from published assets. GitHub marked 84 of the 133 tags immutable. A future archive needs to map each file to its exact original tag and digest without changing release history.

| Package group | Files | Extracted target trees | Linux x64 check |
| --- | ---: | ---: | --- |
| Current native builds | 16 | 63 | 13 commands returned help. Three Windows previews had no Linux build. |
| Earlier native builds | 94 | 375 | 75 commands returned help. Nineteen Windows previews had no Linux build. |
| Offline resources and catalogs | 23 | 23 | All 23 opened offline in Chromium. |
| Published StartWiz bootstraps | 3 | 18 | All three passed extraction checks. We did not execute setup. |
| Total | 136 | 479 | 111 managed install and removal checks on Linux x64 |

The [matrix](../results/installer-matrix.tsv) gives each file's exact SHA-256, byte length, release channel, extracted targets and Linux test. A web target counts once. A bootstrap for six targets counts six times. The numbers count repeated versions and shared components. They do not measure unique applications or compiler support.

## Reproduction and limits

1. Use the [pinned builder and instructions](https://github.com/BatchRouter/CoreWiz/tree/63d93a562f319f53b9adf9671e77a3d4fd9b09b8/scripts/ewz). Check the release digest and publisher checksum before extracting. Use ExeWiz 0.5.1 to package each release and verify every target. Compare the output with the matrix. CoreWiz 0.3.0, GrepWiz 0.1.0 and ShellWiz 0.1.0 each reproduced byte for byte in a second local build.
2. Use a disposable user profile for each trusted package. Compare the registered name, version and ID, then compare the managed copy with the original bytes. Use the foreground runner to request help or check the web entry. Remove the app and confirm the input file still matches. Published bootstraps get only an extraction check with `ewiz test FILE --json`.
3. Separately test a visible desktop. On Linux x64 a private X11 display showed the GrepWiz 0.1.0 command prompt and its version output. StartWiz 0.2.0 opened the historical picker with no products selected. The web checks exercised documentation navigation, source disclosure, the gallery and the StartWiz home link. A static scan covered 153 HTML files. External download links still require a network.
4. For earlier SearchWiz releases, expect the original FindWiz identity. For ShellWiz, explicitly request preview mode. For CoreWiz, preserve the original crates beside the source viewer. These exceptions matter when testing an upgrade or selecting the correct entry point.

The [six-host installation run](https://github.com/BatchRouter/CoreWiz/actions/runs/50823907133) covers the 16 current native packages. The historical Linux results cannot qualify the remaining Windows and Mac desktops. Before public distribution, test signing, OS prompts, upgrade and rollback, then verify the uploaded bytes anonymously. An archive digest alone does not authenticate a publisher.

## Repeat checks and a native desktop example

A [second installer run](https://github.com/BatchRouter/CoreWiz/actions/runs/50847554461) passed the same 63 install and removal paths across all six hosts. The 60 packages with command entries returned help. On 21 December, a new query of public releases reproduced the tag, channel, immutability and EWZ asset list in the [release ledger](https://github.com/BatchRouter/CoreWiz/blob/b9bb147/docs/ewz-coverage.md). All 14 installed Linux commands reported their latest release versions. CoreWiz, DesignWiz and DocWiz supplied local resources. FileWiz, KeyWiz and ShellWiz had Windows-only builds.

The [CoreWiz mount inspector](https://github.com/BatchRouter/CoreWiz/tree/b9bb147/examples/desktop) is a separate native example for the two libraries. The [command checks](https://github.com/BatchRouter/CoreWiz/actions/runs/50853163067) ran on Windows x64, Linux x64 and both Mac architectures. A local Linux x64 EWZ exposed that same binary through a desktop entry and an adjacent `ewz-cli`. Terminal execution through the EWZ matched direct command results for escaped paths, Unicode, invalid UTF-8 bytes and invalid arguments. In the [desktop test](https://github.com/BatchRouter/CoreWiz/blob/b9bb147/docs/wiz-audit.md#native-corewiz-example), resetting a changed field restored the original screenshot. The example uses a prebuilt executable and stays outside the 136-tag history.

## Testing the launcher as its own application

The ExeWiz 0.5.1 kits contain four demo packages. The [new Linux x64 kit](https://github.com/BatchRouter/ExeWiz/actions/runs/50842096401) ships without them. Removing those four files unconditionally broke packaging for the smaller kit. The builder now removes a known demo only when present. The format still rejects unexpected nested packages.

A local replay used all 18 published files for 0.5.1. The six old kits reproduced the installer digest in the matrix. A separate compatibility check replaced only the Linux x64 input with the new kit. All six targets passed extraction. That deliberately mixed set was a test fixture. It cannot qualify a release.

Keep the six kit artifacts separate until their checksums and copies of the manual agree. A flat download can silently replace one host's manual or checksum list with another's. The [release workflow](../../.github/workflows/release.yml) builds all inputs at one revision. It keeps standalone platform installers available for machines without an EWZ handler.

## Implications for the source format

Keep independent results for package integrity, compiler output and runtime behavior. Record the intended target and the actual host architecture, then check the resulting executable and native dependencies. A package that launches through a browser, interpreter or embedded executable must keep that classification even when its visual tests pass. Use the [source-only conformance suite](../../sdk/conformance/README.md) to compare compiler profiles separately.
