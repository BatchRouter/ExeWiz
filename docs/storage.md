# Package storage and large games

ExeWiz packages contain the app files, a manifest and an optional signature. A package includes the builds it needs to run offline. ZIP remains the outer container. ExeWiz uses ZIP64 metadata when sizes, offsets or member counts exceed the limits of ordinary ZIP.

## Format versions

| Manifest format | When the packager uses it |
|---|---|
| `exewiz-1` | Ordinary web or native package using the original storage profile. |
| `exewiz-2` | A package in that profile where optional ZipWiz compression produced a smaller result. |
| `exewiz-3` | A package with shared files, a Lua or WASI entry, or data beyond the original storage profile. It may also use ZipWiz compression. |
| `exewiz-4` | A platform-specific package with one to five native builds. Requires ExeWiz 0.5.0 or later and supports format 3 storage, sharing and compression. |

The file extensions stay the same. Use a launcher that supports the manifest format. Newer launchers can open earlier valid packages. Use `ewiz inspect Game.ewz` to see the format and digest.

## How shared files work

A native release often carries the same maps, music, images or fonts in several builds. ExeWiz groups files across targets when their bytes and executable flag agree. Files can have different names or live in different folders. The packer first compares sizes. It then uses SHA-256 to compare file contents.

Each shared file has a single physical ZIP member under `shared/data/` or `shared/exec/`, named by its SHA-256 digest. The manifest contains a logical record for each path. Its `storage` field is `"shared"`. Each build receives the bytes at its own path when staged. Extraction creates independent regular files. App modifications to one runtime file do not change another target or the source package.

The reader checks that a shared member serves multiple targets with matching sizes, hashes, executable flags and codecs. It rejects unexpected members and conflicting references. Each physical shared member is verified once during inspection. Testing stages each target in turn and reports its own file count and expanded bytes.

## Deduplication and ZipWiz compression

Deduplication removes duplicate stored files automatically. Optional ZipWiz compression compares each eligible file with its Deflate representation. A shared file is compressed once. Each logical record pointing to it carries the chosen codec. A compressed member is stored in ZIP as a single Zstandard frame. The reader bounds the frame's window and output size. The complete candidate is used only if it is smaller.

`ewiz pack recipe.json -o Game.ewz --test` builds with standard compression. Add `--compression zipwiz` to try ZipWiz as well. Compare the savings report against the standard package for the same recipe. The standard package already shares identical files.

The packer stages the archive before moving it into place. ZipWiz may temporarily keep both archives and use an expanded and a compressed scratch file for the member under consideration. Leave free space on the output volume. A failed stage leaves the existing output alone. Use a new filename outside the source folders.

## Storage limits

Limits are ceilings. A system can run out of disk space or reach its filesystem limits earlier. The expanded size and file count count each logical path, even when multiple targets share the same bytes in the archive.

| Limit | Formats 1 and 2 | Format 3 |
|---|---:|---:|
| Packed archive | Under 4 GiB minus 128 MiB | 1 TiB |
| A file after extraction | 2 GiB | 256 GiB |
| All files after expansion | 16 GiB | 2 TiB |
| Logical payload file count | 20,000 | 200,000 |
| Manifest | 8 MiB | 64 MiB |
| ZIP central directory | 16 MiB | 96 MiB |

A large format 3 package can still use ordinary ZIP headers when its compressed storage fits. ZIP64 extends the 4 GiB ZIP32 size and offset limits. Use a filesystem that supports large files and has enough space for the package and the largest target's extracted files. FAT32 is unsuitable for an archive larger than its per-file size limit.

Manifest and ZIP safety checks still apply to ZIP64. The reader bounds the entry count and central directory before opening member streams. It accepts regular file entries with Stored or Deflate methods in the outer ZIP. Paths under each build's root use portable ASCII names with at most 240 bytes and 32 directory levels. Symlinks, junctions, special files, device names and paths that conflict on case-insensitive filesystems are refused. Empty directories are omitted. See the [recipe and packaging guide](packaging.md).

## Verify and distribute

1. Build on a filesystem with enough scratch space and compare the reported package size with the build folders. Save a SHA-256 digest for the package you distribute.
2. Run `ewiz test Game.ewz` or `ewiz test Game.ewz --json`. It reads and temporarily stages each build without opening the game. Allow time for hashing, decompression and filesystem writes.
3. Test the actual game on its supported machines. Check short and long launch paths, loading, saving, upgrades, and install and removal behavior. Put durable game saves in the app's per-user data location.
4. Distribute to launchers that understand the package format. Preserve the normal checks for native code and signing. The built-in updater still limits each incoming package to under 4 GiB minus 128 MiB. For larger releases, distribute the full file separately. See the [update guide](updates.md).

See the [format and runtime architecture](../ARCHITECTURE.md) and [terminal guide](../TERMINAL.md) for background.
