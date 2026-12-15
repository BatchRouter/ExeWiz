use super::*;
use tempfile::NamedTempFile;
use zip::ZipArchive;
use zipwiz_model::{Options, Source};

const MIN_CANDIDATE_BYTES: u64 = 4 * 1024;
const CODEC_RECORD_BYTES: u64 = b",\"codec\":\"zstd\"".len() as u64;
const ZIPWIZ_LEVEL: i32 = 15;

/// Try the ZipWiz single-file stream writer on eligible payloads from the
/// already staged package. Reuse two private scratch files for each attempt.
pub(super) fn candidate(
    parent: &Path,
    standard: &NamedTempFile,
    mut manifest: Manifest,
    key: Option<&SigningKey>,
) -> Result<Option<NamedTempFile>> {
    if !manifest
        .builds
        .iter()
        .flat_map(|build| &build.files)
        .any(|file| file.size >= MIN_CANDIDATE_BYTES)
    {
        return Ok(None);
    }

    let scratch = tempfile::Builder::new()
        .prefix(".ewiz-codec-")
        .tempdir_in(parent)?;
    let raw = scratch.path().join("payload");
    let compressed = scratch.path().join("payload.zst");
    let mut output = NamedTempFile::new_in(parent)?;
    let mut writer = ZipWriter::new(CappedWriter(output.as_file_mut()));
    let mut zip = ZipArchive::new(BufReader::new(standard.reopen()?))?;
    let options = Options {
        format: Some("zst".to_owned()),
        level: Some(ZIPWIZ_LEVEL),
        ..Options::default()
    };
    let mut changed = false;
    let mut processed = BTreeMap::new();
    for build in &mut manifest.builds {
        for record in &mut build.files {
            let name = record.archive_name(&build.target);
            if let Some(codec) = processed.get(&name) {
                record.codec = *codec;
                continue;
            }
            let mut member = zip.by_name(&name)?;
            let legacy_size = member.compressed_size();
            if record.size >= MIN_CANDIDATE_BYTES && legacy_size > CODEC_RECORD_BYTES {
                let mut scratch_file = File::create(&raw)?;
                let digest = stream(&mut member, record.size, &mut scratch_file)?;
                ensure!(digest == record.sha256, "Staged payload changed: {name}");
                drop(scratch_file);
                let source = Source {
                    path: raw.clone(),
                    name: "payload".to_owned(),
                    size: record.size,
                    is_dir: false,
                };
                zipwiz_formats::create(&compressed, &[source], &options)
                    .with_context(|| format!("Compress {name} with ZipWiz"))?;
                let mut stored = BufReader::new(File::open(&compressed)?);
                let stored_size = stored.get_ref().metadata()?.len();
                if stored_size < record.size
                    && stored_size.saturating_add(CODEC_RECORD_BYTES) < legacy_size
                {
                    let mode = if record.executable { 0o755 } else { 0o644 };
                    writer.start_file(
                        &name,
                        write_options(CompressionMethod::Stored)
                            .unix_permissions(mode)
                            .large_file(stored_size >= zip::ZIP64_BYTES_THR),
                    )?;
                    ensure!(
                        io::copy(&mut stored, &mut writer)? == stored_size,
                        "Compressed scratch payload changed"
                    );
                    record.codec = Some(Codec::Zstd);
                    processed.insert(name, record.codec);
                    changed = true;
                    continue;
                }
                drop(member);
                member = zip.by_name(&name)?;
            }
            writer.raw_copy_file(member)?;
            processed.insert(name, record.codec);
        }
    }
    if !changed {
        return Ok(None);
    }
    if manifest.format == FORMAT {
        manifest.format = ZIPWIZ_FORMAT.to_owned();
    }
    write_manifest(&mut writer, &manifest, key)?;
    writer.finish()?;
    Ok(Some(output))
}
