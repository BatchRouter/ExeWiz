use super::layout::{self, Layout};
use super::*;
use std::io::BufRead;
use zip::read::ZipReadOptions;
use zip::{ZipArchive, read::ZipFile};

type Archive = ZipArchive<BufReader<File>>;

/// Fast path for a package already inspected by the manager. Bind the
/// manifest to the previously verified bytes before using any path in it.
pub(super) fn manifest_for_digest(path: &Path, expected: &str) -> Result<Manifest> {
    let file = open_regular(path)?;
    let size = file.metadata()?.len();
    ensure!(size <= MAX_ARCHIVE, "Archive is too large");
    let mut reader = BufReader::new(file);
    let layout = layout::preflight(&mut reader, size)?;
    let mut archive = ZipArchive::new(reader)?;
    let bytes = read_member(&mut archive, MANIFEST, MAX_MANIFEST)?;
    let mut reader = archive.into_inner();
    reader.rewind()?;
    ensure!(
        stream(&mut reader, size, &mut io::sink())? == expected,
        "Package changed since review"
    );
    let manifest: Manifest = serde_json::from_slice(&bytes)?;
    validate_format(&manifest, &layout, size, bytes.len() as u64)?;
    for build in &manifest.builds {
        portable_path(&build.entry)?;
        validate_paths(build.files.iter().map(|r| r.path.as_str()))?;
    }
    Ok(manifest)
}

/// Inventory checks the signed manifest and the digest of the *whole*
/// container on the same handle. It deliberately cannot produce an App.
pub(super) fn inventory_manifest(path: &Path, expected: &str) -> Result<Manifest> {
    let file = open_regular(path)?;
    let size = file.metadata()?.len();
    ensure!(size <= MAX_ARCHIVE, "Package exceeds the 1 TiB size limit");
    let mut reader = BufReader::new(file);
    let layout = layout::preflight(&mut reader, size)?;
    let (manifest, zip) = checked_manifest(reader, &layout, size)?;
    let mut reader = zip.into_inner();
    reader.rewind()?;
    ensure!(
        stream(&mut reader, size, &mut io::sink())? == expected,
        "Package changed since installation"
    );
    Ok(manifest)
}

pub(super) enum Mode<'a> {
    Inspect,
    Extract(&'a str, &'a str, &'a Path),
    Test(&'a str, &'a mut dyn FnMut(&Path, Entry) -> Result<()>),
}

pub(super) fn verify(path: &Path, mode: Mode<'_>) -> Result<(Manifest, String, Option<String>)> {
    let file = open_regular(path)?;
    let size = file.metadata()?.len();
    ensure!(size <= MAX_ARCHIVE, "Package exceeds the 1 TiB size limit");
    let mut reader = BufReader::new(file);
    let layout = layout::preflight(&mut reader, size)?;
    reader.rewind()?;
    let digest = stream(&mut reader, size, &mut io::sink()).context("Hash package")?;
    if let Mode::Extract(expected, ..) | Mode::Test(expected, _) = &mode {
        ensure!(digest == *expected, "Package digest changed since review");
    }

    let (manifest, zip) = checked_manifest(reader, &layout, size)?;
    verify_payload(manifest, mode, zip, size, digest)
}

fn checked_manifest(
    reader: BufReader<File>,
    layout: &Layout,
    size: u64,
) -> Result<(Manifest, Archive)> {
    let mut zip = ZipArchive::new(reader).context("Open ExeWiz ZIP")?;
    ensure!(
        zip.central_directory_start() == layout.central
            && zip.offset() == 0
            && zip.len() == layout.count
            && !zip.metadata().has_duplicate_names()
            && !zip.has_overlapping_files()?,
        "Package ZIP has an invalid or ambiguous layout"
    );

    let bytes = read_member(&mut zip, MANIFEST, MAX_MANIFEST)?;
    let manifest: Manifest = serde_json::from_slice(&bytes).context("Invalid ExeWiz manifest")?;
    validate_format(&manifest, layout, size, bytes.len() as u64)?;
    if let Some(key) = &manifest.signer {
        let key = parse_hex::<32>(key).context("Invalid Ed25519 public key")?;
        let key = VerifyingKey::from_bytes(&key)?;
        let signature = read_member(&mut zip, SIGNATURE, 64)?;
        let signature = Signature::from_slice(&signature)?;
        key.verify_strict(&bytes, &signature)
            .context("Package signature verification failed")?;
    }
    ensure!(
        manifest.update.is_none() || manifest.signer.is_some(),
        "Update source requires an Ed25519 signature"
    );
    validate_metadata(
        &manifest.id,
        &manifest.name,
        &manifest.version,
        &manifest.mode,
        manifest.update.as_deref(),
    )?;
    let errors = coverage(
        manifest.builds.iter().map(|build| &build.target),
        manifest.format == PLATFORM_FORMAT,
    );
    ensure!(
        errors.is_empty(),
        "Invalid package coverage: {}",
        errors.join(", ")
    );

    let expected = expected_members(&manifest)?;
    let names = zip
        .file_names()
        .collect::<zip::result::ZipResult<BTreeSet<_>>>()?;
    ensure!(
        names
            .iter()
            .map(std::borrow::Cow::as_ref)
            .eq(expected.iter().map(String::as_str)),
        "ZIP members do not match the manifest"
    );

    Ok((manifest, zip))
}

fn verify_payload(
    manifest: Manifest,
    mut mode: Mode<'_>,
    mut zip: Archive,
    size: u64,
    digest: String,
) -> Result<(Manifest, String, Option<String>)> {
    let mut entry = None;
    let mut verified = BTreeSet::new();
    for build in &manifest.builds {
        // The test visits every build, keeping only one private staging tree on disk.
        let temporary = if matches!(mode, Mode::Test(..)) {
            let mut builder = tempfile::Builder::new();
            builder.prefix("ewiz-test-");
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                builder.permissions(fs::Permissions::from_mode(0o700));
            }
            Some(
                builder
                    .tempdir()
                    .context("Create a private temporary test directory")?,
            )
        } else {
            None
        };
        let destination = match &mode {
            Mode::Extract(_, target, dest) if *target == build.target => Some(*dest),
            _ => temporary.as_ref().map(|directory| directory.path()),
        };
        let binary = native::check_entry(
            &build.target,
            &build.entry,
            |name| build.record(name).map(|file| file.size),
            |name, offset, length| {
                let record = build
                    .record(name)
                    .context("Entry is missing from the manifest")?;
                let name = record.archive_name(&build.target);
                use_payload(&mut zip, &name, record, false, |input| {
                    let discarded =
                        io::copy(&mut Read::take(&mut *input, offset), &mut io::sink())?;
                    ensure!(discarded == offset, "Truncated entry {name}");
                    let mut buffer = vec![0; length];
                    input.read_exact(&mut buffer)?;
                    Ok(buffer)
                })
            },
        )
        .with_context(|| format!("Check {} executable", build.target))?;
        ensure!(
            is_portable_target(&build.target)
                || build
                    .record(&binary)
                    .is_some_and(|record| record.executable),
            "Native entry must be marked executable in the manifest"
        );
        if let Some(dest) = destination
            && let Ok(free) = crate::platform::free_space(dest)
        {
            enough_room(build, free)?;
        }
        for record in &build.files {
            let name = record.archive_name(&build.target);
            let actual = if let Some(dest) = destination {
                let full_path = dest.join(&record.path);
                fs::create_dir_all(full_path.parent().context("Missing staging parent")?)?;
                let mut output = File::create_new(&full_path)
                    .with_context(|| format!("Create staged file {}", full_path.display()))?;
                let digest = use_payload(&mut zip, &name, record, true, |input| {
                    stream(input, record.size, &mut output)
                        .with_context(|| format!("Stage {} for {}", record.path, build.target))
                })?;
                #[cfg(unix)]
                {
                    use std::os::unix::fs::PermissionsExt;
                    output.set_permissions(fs::Permissions::from_mode(permissions(record)))?;
                }
                digest
            } else if record.storage.is_none() || !verified.contains(&name) {
                use_payload(&mut zip, &name, record, true, |input| {
                    stream(input, record.size, &mut io::sink())
                })?
            } else {
                continue;
            };
            ensure!(actual == record.sha256, "Payload digest mismatch: {name}");
            if record.storage.is_some() {
                verified.insert(name);
            }
        }
        if let Mode::Test(_, visit) = &mut mode {
            let temporary = temporary.context("Missing temporary directory")?;
            let checked = checked_build(build, temporary.path())
                .and_then(|entry| visit(temporary.path(), entry))
                .with_context(|| format!("Test {} payload", build.target));
            let cleanup = temporary.close().context("Remove temporary test files");
            checked?;
            cleanup?;
        } else if destination.is_some() {
            entry = Some(build.entry.clone());
        }
    }
    if matches!(mode, Mode::Extract(..)) {
        ensure!(
            entry.is_some(),
            "No compatible payload for the requested target"
        );
    }
    let mut reader = zip.into_inner();
    reader.rewind()?;
    ensure!(
        stream(&mut reader, size, &mut io::sink())? == digest,
        "Package changed while it was being verified"
    );
    Ok((manifest, digest, entry))
}

/// A small package can hold files that unpack to far more than the disk has.
fn enough_room(build: &Build, free: u64) -> Result<()> {
    let size: u64 = build.files.iter().map(|file| file.size).sum();
    ensure!(
        size <= free,
        "This app needs {} MB of disk space, and {} MB is free",
        size.div_ceil(1_000_000),
        free / 1_000_000
    );
    Ok(())
}

fn validate_format(
    manifest: &Manifest,
    layout: &Layout,
    size: u64,
    manifest_size: u64,
) -> Result<()> {
    if matches!(manifest.format.as_str(), STORAGE_FORMAT | PLATFORM_FORMAT) {
        return Ok(());
    }
    ensure!(
        !layout.zip64
            && layout.length <= layout::LEGACY_MAX_CENTRAL
            && size <= LEGACY_MAX_ARCHIVE
            && manifest_size <= LEGACY_MAX_MANIFEST,
        "Legacy ExeWiz format exceeds its ZIP32 storage limits"
    );
    ensure!(
        manifest
            .builds
            .iter()
            .all(|build| !matches!(build.target.as_str(), "wasi" | "lua")),
        "WASI and Lua packages require ExeWiz format 3"
    );
    let mut has_zstd = false;
    for record in manifest.builds.iter().flat_map(|build| &build.files) {
        ensure!(
            record.storage.is_none(),
            "Shared members require ExeWiz format 3"
        );
        has_zstd |= record.codec.is_some();
    }
    match (manifest.format.as_str(), has_zstd) {
        (FORMAT, false) | (ZIPWIZ_FORMAT, true) => Ok(()),
        (FORMAT | ZIPWIZ_FORMAT, _) => bail!("Manifest format and payload codecs do not agree"),
        _ => bail!("Unsupported ExeWiz format: {}", manifest.format),
    }
}

fn expected_members(manifest: &Manifest) -> Result<BTreeSet<String>> {
    let mut budget = Budget::new();
    let mut expected = BTreeSet::from([MANIFEST.to_owned()]);
    if manifest.signer.is_some() {
        expected.insert(SIGNATURE.to_owned());
    }
    let mut shared = BTreeMap::<String, (&Record, usize, bool)>::new();
    for (index, build) in manifest.builds.iter().enumerate() {
        portable_path(&build.entry)?;
        validate_paths(build.files.iter().map(|record| record.path.as_str()))?;
        ensure!(
            build
                .files
                .windows(2)
                .all(|pair| pair[0].path < pair[1].path),
            "Package paths must be sorted and unique"
        );
        for record in &build.files {
            budget.add(record.size)?;
            parse_hex::<32>(&record.sha256).context("Invalid payload digest")?;
            if !matches!(manifest.format.as_str(), STORAGE_FORMAT | PLATFORM_FORMAT) {
                ensure!(
                    record.size <= LEGACY_MAX_MEMBER
                        && budget.count <= LEGACY_MAX_FILES
                        && budget.bytes <= LEGACY_MAX_PAYLOAD,
                    "Legacy payload exceeds its storage limits"
                );
            }
            let name = record.archive_name(&build.target);
            if record.storage.is_some() {
                let (first, target, multiple) =
                    shared.entry(name.clone()).or_insert((record, index, false));
                ensure!(
                    first.equivalent_storage(record),
                    "Inconsistent shared payload aliases: {name}"
                );
                *multiple |= *target != index;
            }
            expected.insert(name);
        }
    }
    ensure!(
        shared.values().all(|(_, _, multiple)| *multiple),
        "A shared ZIP member must be referenced from multiple targets"
    );
    Ok(expected)
}

fn permissions(record: &Record) -> u32 {
    if record.executable { 0o755 } else { 0o644 }
}

fn use_payload<T>(
    zip: &mut Archive,
    name: &str,
    record: &Record,
    complete: bool,
    use_input: impl FnOnce(&mut dyn Read) -> Result<T>,
) -> Result<T> {
    let mut file = checked_entry(zip, name)?;
    ensure!(
        file.unix_mode()
            .is_some_and(|mode| mode & 0o7777 == permissions(record)),
        "ZIP member has mismatched permissions: {name}"
    );
    match record.codec {
        None => {
            ensure!(
                file.size() == record.size,
                "ZIP member has mismatched size: {name}"
            );
            use_input(&mut file)
        }
        Some(Codec::Zstd) => {
            ensure!(
                file.compression() == CompressionMethod::Stored
                    && file.compressed_size() == file.size()
                    && file.size() < record.size,
                "ZipWiz payload must be a smaller Stored ZIP member: {name}"
            );
            let mut input = BufReader::new(file);
            ensure!(
                input.fill_buf()?.starts_with(b"\x28\xb5\x2f\xfd"),
                "Invalid ZipWiz Zstandard frame: {name}"
            );
            let mut decoder = zstd::stream::read::Decoder::with_buffer(input)?.single_frame();
            decoder.window_log_max(27)?;
            let result =
                use_input(&mut decoder).with_context(|| format!("Decode ZipWiz payload {name}"))?;
            if complete {
                // The caller has consumed exactly the declared output plus an EOF
                // check. Reject a second frame or other unaccounted compressed data.
                ensure!(
                    decoder.into_inner().fill_buf()?.is_empty(),
                    "Trailing data in ZipWiz payload: {name}"
                );
            }
            Ok(result)
        }
    }
}

fn checked_entry<'a>(zip: &'a mut Archive, name: &str) -> Result<ZipFile<'a, BufReader<File>>> {
    let options = ZipReadOptions::new().enforce_header_consistency(true);
    let file = zip
        .by_name_with_options(name, options)
        .with_context(|| format!("Read {name}"))?;
    ensure!(
        !file.is_dir()
            && file.unix_mode().is_some_and(|m| m & 0o170000 == 0o100000)
            && matches!(
                file.compression(),
                CompressionMethod::Stored | CompressionMethod::Deflated
            ),
        "Unsupported ZIP member type or compression: {name}"
    );
    ensure!(
        file.name_raw() == name.as_bytes(),
        "Invalid ZIP member name"
    );
    Ok(file)
}

fn read_member(zip: &mut Archive, name: &str, limit: u64) -> Result<Vec<u8>> {
    let mut file = checked_entry(zip, name)?;
    ensure!(
        file.size() <= limit,
        "Metadata member exceeds its size limit: {name}"
    );
    let size = file.size();
    let mut bytes = Vec::with_capacity(size as usize);
    (&mut file).take(size + 1).read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 == size,
        "Metadata member has the wrong length: {name}"
    );
    Ok(bytes)
}

fn parse_hex<const N: usize>(text: &str) -> Result<[u8; N]> {
    ensure!(
        text.len() == N * 2
            && text
                .bytes()
                .all(|c| c.is_ascii_digit() || matches!(c, b'a'..=b'f')),
        "Need lowercase hexadecimal"
    );
    let mut value = [0; N];
    hex::decode_to_slice(text, &mut value)?;
    Ok(value)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn an_app_larger_than_the_free_space_is_not_unpacked() {
        let file = |path: &str| serde_json::json!({"path": path, "size": 1_500_000_000_u64, "sha256": "", "executable": false});
        let build: Build = serde_json::from_value(serde_json::json!({
            "target": "web", "entry": "a", "files": [file("a"), file("b")]
        }))
        .unwrap();
        enough_room(&build, 3_000_000_000).unwrap();
        let error = enough_room(&build, 2_000_000_000).unwrap_err().to_string();
        assert!(
            error.contains("3000 MB") && error.contains("2000 MB"),
            "{error}"
        );
    }
}
