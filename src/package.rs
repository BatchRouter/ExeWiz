//! ExeWiz package creation, verification and extraction.

mod compression;
mod container;
mod layout;
mod native;
mod storage;

use std::collections::{BTreeMap, BTreeSet};
use std::ffi::OsStr;
use std::fs::{self, File, Metadata};
use std::io::{self, BufReader, Read, Seek, SeekFrom, Write};
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, bail, ensure};
use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use ring::digest::{Context as DigestContext, SHA256};
use serde::{Deserialize, Serialize};
use zip::write::SimpleFileOptions;
use zip::{CompressionMethod, DateTime, System, ZipWriter};

use crate::{Entry, Info, Recipe, Source};

const FORMAT: &str = "exewiz-1";
const ZIPWIZ_FORMAT: &str = "exewiz-2";
const STORAGE_FORMAT: &str = "exewiz-3";
const PLATFORM_FORMAT: &str = "exewiz-4";
const MANIFEST: &str = "manifest.json";
const SIGNATURE: &str = "manifest.sig";
const GIB: u64 = 1 << 30;
const LEGACY_MAX_MANIFEST: u64 = 8 << 20;
const LEGACY_MAX_MEMBER: u64 = 2 * GIB;
const LEGACY_MAX_PAYLOAD: u64 = 16 * GIB;
const LEGACY_MAX_FILES: usize = 20_000;
const LEGACY_MAX_ARCHIVE: u64 = u32::MAX as u64 - (128 << 20);
const MAX_MANIFEST: u64 = 64 << 20;
const MAX_MEMBER: u64 = 256 * GIB;
const MAX_PAYLOAD: u64 = 2048 * GIB;
const MAX_FILES: usize = 200_000;
pub(super) const MAX_ARCHIVE: u64 = 1024 * GIB;
/// Single-payload platform-neutral package targets.
pub const PORTABLE_TARGETS: [&str; 3] = ["web", "wasi", "lua"];

pub fn is_portable_target(target: &str) -> bool {
    PORTABLE_TARGETS.contains(&target)
}
/// Native targets. Universal packages must cover this entire set.
pub const NATIVE_TARGETS: [&str; 6] = [
    "windows-x64",
    "windows-arm64",
    "macos-x64",
    "macos-arm64",
    "linux-x64",
    "linux-arm64",
];
/// Select the native target for this launcher.
pub fn host_target() -> Result<String> {
    let arch = match std::env::consts::ARCH {
        "x86_64" => "x64",
        "aarch64" => "arm64",
        other => bail!("Unsupported host CPU {other}"),
    };
    let name = format!("{}-{arch}", std::env::consts::OS);
    ensure!(
        NATIVE_TARGETS.contains(&name.as_str()),
        "Unsupported host {name}"
    );
    Ok(name)
}

pub(crate) fn check_compiler_output(path: &Path) -> Result<()> {
    let mut file = open_regular(path)?;
    let len = file.metadata()?.len();
    native::check_executable(
        &host_target()?,
        path.file_name()
            .and_then(OsStr::to_str)
            .context("Missing program name")?,
        len,
        |offset, size| {
            ensure!(
                offset
                    .checked_add(size as u64)
                    .is_some_and(|end| end <= len),
                "Truncated compiler output"
            );
            file.seek(SeekFrom::Start(offset))?;
            let mut bytes = vec![0; size];
            file.read_exact(&mut bytes)?;
            Ok(bytes)
        },
    )
}

/// Default extension for new packages, without the dot.
pub const PRIMARY_EXTENSION: &str = "ewz";
/// Supported extensions, with the preferred extension first.
pub const PACKAGE_EXTENSIONS: [&str; 2] = [PRIMARY_EXTENSION, "ewiz"];

/// Check the file extension. This does not read or authenticate the package.
pub fn is_package(path: &Path) -> bool {
    PACKAGE_EXTENSIONS
        .iter()
        .any(|extension| has_extension(path, extension))
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Manifest {
    format: String,
    id: String,
    name: String,
    version: String,
    mode: String,
    update: Option<String>,
    signer: Option<String>,
    builds: Vec<Build>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Build {
    target: String,
    entry: String,
    files: Vec<Record>,
}

#[derive(Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Record {
    path: String,
    size: u64,
    sha256: String,
    executable: bool,
    #[serde(
        default,
        deserialize_with = "present_field",
        skip_serializing_if = "Option::is_none"
    )]
    codec: Option<Codec>,
    #[serde(
        default,
        deserialize_with = "present_field",
        skip_serializing_if = "Option::is_none"
    )]
    storage: Option<Storage>,
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq, Serialize)]
#[serde(rename_all = "lowercase")]
enum Codec {
    Zstd,
}

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
enum Storage {
    Shared,
}

impl Record {
    fn archive_name(&self, target: &str) -> String {
        match self.storage {
            None => payload(target, &self.path),
            Some(Storage::Shared) => {
                let mode = if self.executable { "exec" } else { "data" };
                format!("shared/{mode}/{}", self.sha256)
            }
        }
    }

    fn equivalent_storage(&self, other: &Self) -> bool {
        self.size == other.size
            && self.sha256 == other.sha256
            && self.executable == other.executable
            && self.codec == other.codec
    }
}

fn present_field<'de, D, T>(deserializer: D) -> std::result::Result<Option<T>, D::Error>
where
    D: serde::Deserializer<'de>,
    T: Deserialize<'de>,
{
    T::deserialize(deserializer).map(Some)
}

impl Build {
    fn record(&self, name: &str) -> Option<&Record> {
        self.files
            .binary_search_by(|file| file.path.as_str().cmp(name))
            .ok()
            .map(|index| &self.files[index])
    }
}

impl Manifest {
    fn into_info(self, digest: String) -> Info {
        Info {
            format: self.format,
            id: self.id,
            name: self.name,
            version: self.version,
            mode: self.mode,
            update: self.update,
            signer: self.signer,
            digest,
            targets: self.builds.into_iter().map(|build| build.target).collect(),
        }
    }
}

struct SourceTree {
    root: PathBuf,
    entry: String,
    files: BTreeMap<String, Metadata>,
    binary: String,
}

struct Budget {
    bytes: u64,
    count: usize,
}

impl Budget {
    fn new() -> Self {
        Self { bytes: 0, count: 0 }
    }

    fn add(&mut self, size: u64) -> Result<()> {
        ensure!(
            size <= MAX_MEMBER,
            "A package file exceeds the 256 GiB limit"
        );
        self.bytes += size;
        self.count += 1;
        ensure!(
            self.bytes <= MAX_PAYLOAD,
            "Payload exceeds the 2 TiB logical limit"
        );
        ensure!(
            self.count <= MAX_FILES,
            "Payload exceeds the 200,000 file limit"
        );
        Ok(())
    }
}

/// Check the coverage and executable headers of all source trees without running them.
pub fn check(recipe: &Recipe) -> Result<Vec<String>> {
    Ok(plan(recipe, false)?.into_keys().collect())
}

/// Check one staged build without requiring a complete release recipe.
pub fn check_source(source: &Source) -> Result<()> {
    plan_source(source, &mut Budget::new()).map(|_| ())
}

/// Create an offline package. If supplied, the seed signs the exact manifest bytes.
pub fn pack(recipe: &Recipe, output: &Path, seed: Option<&[u8; 32]>) -> Result<Info> {
    pack_with_compression(recipe, output, seed, false).map(|(info, _)| info)
}

/// Optionally use ZipWiz compression. Return the final package info and the
/// number of bytes the corresponding standard package would have used.
pub fn pack_with_compression(
    recipe: &Recipe,
    output: &Path,
    seed: Option<&[u8; 32]>,
    zipwiz: bool,
) -> Result<(Info, u64)> {
    pack_for_platforms(recipe, output, seed, zipwiz, false)
}

/// Require every native target by default. Explicit platform-specific releases
/// use a new format so older launchers cannot mistake them for universal apps.
pub fn pack_for_platforms(
    recipe: &Recipe,
    output: &Path,
    seed: Option<&[u8; 32]>,
    zipwiz: bool,
    platform_specific: bool,
) -> Result<(Info, u64)> {
    ensure!(
        recipe.update.is_none() || seed.is_some(),
        "Sign the package before setting an update source"
    );
    ensure!(
        is_package(output),
        "Output filename must end in .ewz or .ewiz"
    );
    let trees = plan(recipe, platform_specific)?;
    let parent = output
        .parent()
        .filter(|path| !path.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    let parent = fs::canonicalize(parent).context("The output folder must already exist")?;
    ensure!(
        trees.values().all(|tree| !parent.starts_with(&tree.root)),
        "Choose an output folder outside all build source folders"
    );
    let output = parent.join(output.file_name().context("Output must be a file")?);
    ensure!(
        !output.exists(),
        "Output package already exists: {}",
        output.display()
    );
    let mut temporary = staging_package(&parent).context("Create staging package")?;
    let shared = storage::source_sharing(&trees, seed)?;
    let key = seed.map(SigningKey::from_bytes);
    let mut manifest = Manifest {
        format: if platform_specific {
            PLATFORM_FORMAT.into()
        } else if storage::needs_storage_format(&trees, &shared) {
            STORAGE_FORMAT.into()
        } else {
            FORMAT.into()
        },
        id: recipe.id.clone(),
        name: recipe.name.clone(),
        version: recipe.version.clone(),
        mode: recipe.mode.clone(),
        update: recipe.update.clone(),
        signer: key
            .as_ref()
            .map(|key| hex::encode(key.verifying_key().to_bytes())),
        builds: Vec::new(),
    };
    {
        let options = write_options(CompressionMethod::Deflated);
        let mut zip = ZipWriter::new(CappedWriter(temporary.as_file_mut()));
        let mut stored = BTreeSet::new();
        for (target, tree) in trees {
            let mut build = Build {
                target,
                entry: tree.entry,
                files: Vec::new(),
            };
            for (name, metadata) in tree.files {
                let input = tree.root.join(&name);
                let expected_size = metadata.len();
                let mut file = storage::open_source_file(&input, expected_size, seed)?;
                let executable = !is_portable_target(&build.target)
                    && (name == tree.binary || executable_file(&mut file, &metadata)?);
                let source = shared.get(&build.target).and_then(|files| files.get(&name));
                let mut record = Record {
                    path: name,
                    size: expected_size,
                    sha256: source
                        .map(|source| source.sha256.clone())
                        .unwrap_or_default(),
                    executable,
                    codec: None,
                    storage: source.map(|_| Storage::Shared),
                };
                if let Some(source) = source {
                    ensure!(
                        source.executable == executable,
                        "Source mode changed: {}",
                        input.display()
                    );
                }
                let member = record.archive_name(&build.target);
                if record.storage.is_none() || stored.insert(member.clone()) {
                    let mode = if executable { 0o755 } else { 0o644 };
                    zip.start_file(
                        member,
                        options
                            .unix_permissions(mode)
                            .large_file(expected_size >= zip::ZIP64_BYTES_THR),
                    )?;
                    let sha256 = stream(&mut file, expected_size, &mut zip)?;
                    ensure!(
                        source.is_none_or(|source| sha256 == source.sha256),
                        "Shared source changed during packaging: {}",
                        input.display()
                    );
                    record.sha256 = sha256;
                }
                build.files.push(record);
            }
            manifest.builds.push(build);
        }
        write_manifest(&mut zip, &manifest, key.as_ref())?;
        zip.finish()?;
    }
    let standard_size = temporary.as_file().metadata()?.len();
    if zipwiz
        && let Some(candidate) = compression::candidate(&parent, &temporary, manifest, key.as_ref())
            .context("Compare ZipWiz compression")?
        && candidate.as_file().metadata()?.len() < standard_size
    {
        temporary = candidate;
    }
    temporary
        .as_file()
        .sync_all()
        .context("Write staging package")?;
    let info = inspect(temporary.path()).context("Verify generated package")?;
    wiz_base::save::persist_new(temporary.into_temp_path(), &output)
        .context("Publish package without overwriting existing files")?;
    Ok((info, standard_size))
}

/// A new package may be read by whoever may read other new files, for example
/// a web server. Temporary files are private unless they say otherwise.
fn staging_package(parent: &Path) -> io::Result<tempfile::NamedTempFile> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let open = fs::Permissions::from_mode(0o666);
        tempfile::Builder::new()
            .permissions(open)
            .tempfile_in(parent)
    }
    #[cfg(not(unix))]
    tempfile::NamedTempFile::new_in(parent)
}

fn write_options(method: CompressionMethod) -> SimpleFileOptions {
    SimpleFileOptions::default()
        .system(System::Unix)
        // ZipWiz enables ZIP's time feature. Keep the original fixed timestamp.
        .last_modified_time(DateTime::default())
        .compression_method(method)
}

fn write_manifest<W: Write + Seek>(
    zip: &mut ZipWriter<W>,
    manifest: &Manifest,
    key: Option<&SigningKey>,
) -> Result<()> {
    let bytes = serde_json::to_vec(manifest)?;
    ensure!(
        bytes.len() as u64 <= MAX_MANIFEST,
        "Package manifest exceeds 64 MiB"
    );
    let options = write_options(CompressionMethod::Deflated);
    zip.start_file(MANIFEST, options)?;
    zip.write_all(&bytes)?;
    if let Some(key) = key {
        zip.start_file(SIGNATURE, options)?;
        zip.write_all(&key.sign(&bytes).to_bytes())?;
    }
    Ok(())
}

/// Verify the manifest, signature if present, and every payload file.
pub fn inspect(path: &Path) -> Result<Info> {
    let (manifest, digest, _) = container::verify(path, container::Mode::Inspect)?;
    Ok(manifest.into_info(digest))
}

/// Read-only inventory never authorizes a launch or a change. Without an
/// exact receipt match, inspect the complete payload as for a new file.
pub(crate) fn inventory(path: &Path, expected: Option<&str>) -> Result<Info> {
    if let Some(expected) = expected
        && let Ok(manifest) = container::inventory_manifest(path, expected)
    {
        return Ok(manifest.into_info(expected.to_owned()));
    }
    inspect(path)
}

/// The details of a package that was inspected before, if its bytes are still
/// the same. Saves unpacking every file again.
pub(crate) fn unchanged(path: &Path, digest: &str) -> Result<Info> {
    Ok(container::manifest_for_digest(path, digest)?.into_info(digest.to_owned()))
}

/// Compare an existing working tree against the exact approved archive.
/// No undeclared, modified, or linked files may be executed as trusted code.
pub(crate) fn checked_runtime(
    path: &Path,
    digest: &str,
    target: &str,
    root: &Path,
) -> Result<Entry> {
    let manifest = container::manifest_for_digest(path, digest)?;
    let build = manifest
        .builds
        .iter()
        .find(|b| b.target == target)
        .context("Missing installed build")?;
    checked_build(build, root)
}

/// Stage a previously inspected archive and verify each private tree against
/// the same manifest. A digest check brackets the complete staging pass.
pub(crate) fn test_builds(
    path: &Path,
    digest: &str,
    mut visit: impl FnMut(&Path, Entry) -> Result<()>,
) -> Result<()> {
    container::verify(path, container::Mode::Test(digest, &mut visit))?;
    // Reopen the path once as well. A rename can replace a file while the
    // original descriptor and all of its contents remain unchanged.
    container::manifest_for_digest(path, digest)?;
    Ok(())
}

fn checked_build(build: &Build, root: &Path) -> Result<Entry> {
    let metadata = fs::symlink_metadata(root)?;
    ensure!(
        metadata.is_dir() && !is_link(&metadata),
        "Runtime location was redirected"
    );
    let mut files = BTreeMap::new();
    collect(root, root, &mut files, &mut Budget::new(), 0, false)?;
    ensure!(
        files.len() == build.files.len(),
        "Files in the app folder changed"
    );
    for record in &build.files {
        let meta = files
            .get(&record.path)
            .context("An installed file changed")?;
        ensure!(meta.len() == record.size, "Installed file size changed");
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            ensure!(
                (meta.permissions().mode() & 0o7777)
                    == if record.executable { 0o755 } else { 0o644 },
                "File permissions changed"
            );
        }
        let mut file = open_regular(&root.join(&record.path))?;
        ensure!(
            stream(&mut file, record.size, &mut io::sink())? == record.sha256,
            "Installed file integrity check failed"
        );
    }
    Ok(Entry {
        path: root.join(&build.entry),
        target: build.target.clone(),
    })
}

/// Extract one verified platform to a new or empty destination directory.
pub fn extract(path: &Path, expected_digest: &str, target: &str, dest: &Path) -> Result<Entry> {
    let filename = dest
        .file_name()
        .context("Extraction needs a destination directory name")?;
    let parent = dest
        .parent()
        .filter(|path| !path.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    let parent = fs::canonicalize(parent).context("The extraction parent must already exist")?;
    let destination = parent.join(filename);
    let staging = tempfile::Builder::new()
        .prefix(".ewiz-extract-")
        .tempdir_in(&parent)?;
    let (_, _, entry) = container::verify(
        path,
        container::Mode::Extract(expected_digest, target, staging.path()),
    )?;
    let entry = entry.context("Package has no requested target")?;
    match fs::symlink_metadata(&destination) {
        Ok(metadata) => {
            ensure!(
                metadata.is_dir() && !is_link(&metadata),
                "Extraction destination is not an ordinary directory"
            );
            fs::remove_dir(&destination).context("Extraction destination must be empty")?;
        }
        Err(error) if error.kind() == io::ErrorKind::NotFound => {}
        Err(error) => return Err(error.into()),
    }
    fs::rename(staging.path(), &destination).context("Commit staged extraction")?;
    Ok(Entry {
        path: destination.join(entry),
        target: target.to_owned(),
    })
}

/// Characters that can add lines, reorder text or drive a terminal when shown
/// in a prompt: controls, Unicode line separators and direction characters.
pub use wiz_base::terminal::misleading;

/// Characters that show as empty space.
fn blank(c: char) -> bool {
    c.is_whitespace()
        || matches!(
            c,
            '\u{115f}' | '\u{1160}' | '\u{2800}' | '\u{3164}' | '\u{ffa0}'
        )
}

/// Whether publisher text can be shown in a prompt as it is. A long run of
/// blanks would push the rest to a line of its own.
fn plain(text: &str) -> bool {
    !text.contains(misleading)
        && !text
            .chars()
            .zip(text.chars().skip(1))
            .any(|(a, b)| blank(a) && blank(b))
}

/// A path for a prompt. The sender chooses a downloaded file's name, so replace
/// anything that could pass for the prompt's own text.
pub fn shown_path(path: &Path) -> String {
    let mut shown = String::new();
    let mut after_blank = false;
    for c in path.display().to_string().chars() {
        let c = if misleading(c) { '\u{fffd}' } else { c };
        if !(blank(c) && after_blank) {
            shown.push(if blank(c) { ' ' } else { c });
        }
        after_blank = blank(c);
    }
    shown
}

/// Validate publisher-provided identity, version, mode and update source.
pub fn validate_metadata(
    id: &str,
    name: &str,
    version: &str,
    mode: &str,
    update: Option<&str>,
) -> Result<()> {
    ensure!(
        !id.is_empty()
            && id.len() <= 100
            && id.split('.').all(|part| {
                !part.is_empty()
                    && part.starts_with(|c: char| c.is_ascii_lowercase() || c.is_ascii_digit())
                    && part
                        .bytes()
                        .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-')
            })
            && portable_path(id).is_ok(),
        "Application ID must use lowercase letters, digits, hyphens and dots, such as org.example.game"
    );
    ensure!(
        !name.is_empty() && name.len() <= 160 && name.trim() == name && plain(name),
        "Application name must be nonempty and contain no control characters or repeated spaces"
    );
    ensure!(
        version.len() <= 100 && semver::Version::parse(version).is_ok(),
        "Use a semantic version such as 1.0.0"
    );
    ensure!(
        matches!(mode, "run" | "install"),
        "Package mode must be run or install"
    );
    if let Some(update) = update {
        ensure!(
            update.len() <= 2048 && update.trim() == update && plain(update),
            "Invalid update source"
        );
        if let Some(location) = update.strip_prefix("https://") {
            let url = url::Url::parse(update).context("Invalid HTTPS update source")?;
            ensure!(
                !location.is_empty()
                    && !location.starts_with('/')
                    && !update.contains('\\')
                    && url.has_host()
                    && url.username().is_empty()
                    && url.password().is_none()
                    && url.fragment().is_none(),
                "HTTPS update sources require a host and cannot contain credentials or fragments"
            );
        } else {
            let bytes = update.as_bytes();
            let unix_absolute =
                update.starts_with('/') && !update.starts_with("//") && !update.contains('\\');
            let windows_absolute =
                matches!(bytes, [a, b':', b'\\' | b'/', ..] if a.is_ascii_alphabetic());
            ensure!(
                (unix_absolute || windows_absolute)
                    && update
                        .rsplit(['/', '\\'])
                        .next()
                        .is_some_and(|name| is_package(Path::new(name))),
                "Update source must be an HTTPS URL or an absolute local .ewz or .ewiz path"
            );
        }
    }
    Ok(())
}

fn coverage(
    targets: impl IntoIterator<Item = impl AsRef<str>>,
    platform_specific: bool,
) -> Vec<String> {
    let mut seen = BTreeSet::new();
    let mut problems = Vec::new();
    for target in targets {
        let target = target.as_ref();
        if !NATIVE_TARGETS.contains(&target) && !is_portable_target(target) {
            problems.push(format!("Unknown target {target}"));
        }
        if !seen.insert(target.to_owned()) {
            problems.push(format!("Duplicate target {target}"));
        }
    }
    let portable = seen.iter().any(|target| is_portable_target(target));
    if platform_specific {
        if portable || seen.is_empty() || seen.len() >= NATIVE_TARGETS.len() {
            problems.push("Use --platform-specific only for one to five native builds. Omit it for a portable or universal package.".to_owned());
        }
    } else if portable {
        if seen.len() != 1 {
            problems
                .push("Use exactly one web, WASI or Lua payload, or six native builds".to_owned());
        }
    } else {
        for target in NATIVE_TARGETS {
            if !seen.contains(target) {
                problems.push(format!("Missing {target} build"));
            }
        }
    }
    problems
}

fn plan(recipe: &Recipe, platform_specific: bool) -> Result<BTreeMap<String, SourceTree>> {
    validate_metadata(
        &recipe.id,
        &recipe.name,
        &recipe.version,
        &recipe.mode,
        recipe.update.as_deref(),
    )?;
    ensure!(recipe.sources.len() <= 7, "Too many sources");
    let mut errors = coverage(
        recipe.sources.iter().map(|source| &source.target),
        platform_specific,
    );
    let mut trees = BTreeMap::new();
    let mut budget = Budget::new();
    for source in &recipe.sources {
        match plan_source(source, &mut budget) {
            Ok(tree) => {
                trees.insert(source.target.clone(), tree);
            }
            Err(error) => errors.push(format!("{}: {error:#}", source.target)),
        }
    }
    ensure!(
        errors.is_empty(),
        "Compatibility check failed\n{}",
        errors.join("\n")
    );
    Ok(trees)
}

fn plan_source(source: &Source, budget: &mut Budget) -> Result<SourceTree> {
    let metadata = fs::symlink_metadata(&source.root)
        .with_context(|| format!("Open {}", source.root.display()))?;
    ensure!(
        metadata.is_dir() && !is_link(&metadata),
        "Build source must be an ordinary directory"
    );
    let root = fs::canonicalize(&source.root)?;
    portable_path(&source.entry)?;
    let mut files = BTreeMap::new();
    collect(&root, &root, &mut files, budget, 0, true)?;
    validate_paths(files.keys().map(String::as_str))?;
    let binary = native::check_entry(
        &source.target,
        &source.entry,
        |name| files.get(name).map(Metadata::len),
        |name, offset, length| {
            let mut file = open_regular(&root.join(name))?;
            let mut bytes = vec![0; length];
            file.seek(SeekFrom::Start(offset))?;
            file.read_exact(&mut bytes)?;
            Ok(bytes)
        },
    )?;
    Ok(SourceTree {
        root,
        entry: source.entry.clone(),
        files,
        binary,
    })
}

/// List the files of a folder. A folder to pack may not hold private files. One
/// that was unpacked holds what its publisher put there.
fn collect(
    root: &Path,
    path: &Path,
    files: &mut BTreeMap<String, Metadata>,
    budget: &mut Budget,
    depth: usize,
    packing: bool,
) -> Result<()> {
    ensure!(depth <= 32, "Build source exceeds 32 directory levels");
    for entry in fs::read_dir(path).with_context(|| format!("Read {}", path.display()))? {
        let entry = entry?;
        let path = entry.path();
        let name = path
            .strip_prefix(root)?
            .components()
            .map(|part| {
                part.as_os_str()
                    .to_str()
                    .context("Source filenames must be portable ASCII")
            })
            .collect::<Result<Vec<_>>>()?
            .join("/");
        portable_path(&name)?;
        let leaf = name
            .rsplit('/')
            .next()
            .unwrap_or_default()
            .to_ascii_lowercase();
        let private = matches!(
            leaf.as_str(),
            ".git"
                | ".hg"
                | ".svn"
                | ".git-credentials"
                | ".env"
                | ".npmrc"
                | ".netrc"
                | "id_rsa"
                | "id_ed25519"
        ) || leaf.starts_with(".env.");
        ensure!(
            !packing || !private,
            "Private or version-control file in package input: {name}. Select a clean export folder."
        );
        ensure!(
            !packing
                || !is_package(&path)
                    && !["ewz-key", "ewz-seed", "ewiz-key", "ewiz-seed"]
                        .iter()
                        .any(|extension| has_extension(&path, extension)),
            "Move ExeWiz files and signing keys outside the build source: {name}"
        );
        let metadata = fs::symlink_metadata(&path)?;
        ensure!(
            !is_link(&metadata),
            "Links are unsupported in build sources: {name}"
        );
        if metadata.is_dir() {
            collect(root, &path, files, budget, depth + 1, packing)?;
        } else if metadata.is_file() {
            budget
                .add(metadata.len())
                .with_context(|| format!("Source {name}"))?;
            files.insert(name, metadata);
        } else {
            bail!("Source is not a regular file: {name}");
        }
    }
    Ok(())
}

pub(crate) fn project_files(directory: &Path) -> Result<Vec<(String, PathBuf)>> {
    let meta = fs::symlink_metadata(directory)?;
    ensure!(
        meta.is_dir() && !is_link(&meta),
        "Expected an ordinary project directory"
    );
    let root = fs::canonicalize(directory)?;
    let mut files = BTreeMap::new();
    collect(&root, &root, &mut files, &mut Budget::new(), 0, true)?;
    Ok(files
        .into_keys()
        .map(|name| {
            let path = root.join(&name);
            (name, path)
        })
        .collect())
}

pub(crate) fn open_regular(path: &Path) -> Result<File> {
    let metadata =
        fs::symlink_metadata(path).with_context(|| format!("Open {}", path.display()))?;
    ensure!(
        metadata.is_file() && !is_link(&metadata),
        "Expected an ordinary file: {}",
        path.display()
    );
    Ok(File::open(path)?)
}

fn is_link(metadata: &Metadata) -> bool {
    if metadata.file_type().is_symlink() {
        return true;
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        // Reject reparse points, including directory junctions.
        metadata.file_attributes() & 0x400 != 0
    }
    #[cfg(not(windows))]
    false
}

fn has_extension(path: &Path, extension: &str) -> bool {
    path.extension()
        .and_then(OsStr::to_str)
        .is_some_and(|ext| ext.eq_ignore_ascii_case(extension))
}

fn executable_file(file: &mut File, _metadata: &Metadata) -> Result<bool> {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if _metadata.permissions().mode() & 0o111 != 0 {
            return Ok(true);
        }
    }
    let mut first = [0; 4];
    let count = file.read(&mut first)?;
    file.rewind()?;
    Ok(native::maybe_executable(&first[..count]))
}

/// Validate an archive-relative path for use on all supported desktops.
pub fn portable_path(path: &str) -> Result<()> {
    ensure!(
        !path.is_empty() && path.len() <= 240,
        "Invalid portable path: {path:?}"
    );
    ensure!(
        path.split('/').count() <= 33,
        "Path exceeds the directory depth limit: {path:?}"
    );
    for component in path.split('/') {
        ensure!(
            !component.is_empty()
                && !component.starts_with(' ')
                && !component.ends_with([' ', '.'])
                && component
                    .bytes()
                    .all(|b| b.is_ascii_graphic() && !b"\"<>:\\|?*~".contains(&b) || b == b' '),
            "Path is not a portable ASCII filename: {path:?}"
        );
        let stem = component
            .split('.')
            .next()
            .unwrap_or("")
            .trim_end_matches(' ')
            .to_ascii_uppercase();
        ensure!(
            !matches!(
                stem.as_str(),
                "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
            ) && !["COM", "LPT"].into_iter().any(|prefix| stem
                .strip_prefix(prefix)
                .is_some_and(|suffix| matches!(suffix.as_bytes(), [b'0'..=b'9']))),
            "Path contains a reserved device name: {path:?}"
        );
    }
    Ok(())
}

pub(crate) fn validate_paths<'a>(paths: impl IntoIterator<Item = &'a str>) -> Result<()> {
    let mut found = BTreeMap::<String, (&str, bool)>::new();
    for path in paths {
        portable_path(path)?;
        for (name, file) in path
            .match_indices('/')
            .map(|(pos, _)| (&path[..pos], false))
            .chain(std::iter::once((path, true)))
        {
            if let Some((existing, was_file)) = found.get(&name.to_ascii_lowercase()) {
                ensure!(
                    !file && !was_file && *existing == name,
                    "File or directory paths conflict on case-insensitive systems: {existing} and {name}"
                );
            } else {
                found.insert(name.to_ascii_lowercase(), (name, file));
            }
        }
    }
    Ok(())
}

fn payload(target: &str, file: &str) -> String {
    format!("payload/{target}/{file}")
}

fn stream(
    reader: &mut (impl Read + ?Sized),
    expected_size: u64,
    writer: &mut impl Write,
) -> Result<String> {
    let mut hasher = DigestContext::new(&SHA256);
    let mut remaining = expected_size;
    let mut buffer = [0; 64 * 1024];
    while remaining > 0 {
        let requested = remaining.min(buffer.len() as u64) as usize;
        reader.read_exact(&mut buffer[..requested])?;
        hasher.update(&buffer[..requested]);
        writer.write_all(&buffer[..requested])?;
        remaining -= requested as u64;
    }
    ensure!(
        reader.read(&mut buffer[..1])? == 0,
        "File expanded beyond its declared length"
    );
    Ok(hex::encode(hasher.finish().as_ref()))
}

struct CappedWriter<'a>(&'a mut File);

impl Write for CappedWriter<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.0.stream_position()?.saturating_add(bytes.len() as u64) > MAX_ARCHIVE {
            return Err(io::Error::other("Package exceeds the 1 TiB size limit"));
        }
        self.0.write(bytes)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.0.flush()
    }
}

impl Seek for CappedWriter<'_> {
    fn seek(&mut self, position: SeekFrom) -> io::Result<u64> {
        self.0.seek(position)
    }
}

#[cfg(test)]
mod extension_tests {
    use super::*;

    #[test]
    fn both_package_extensions_are_case_insensitive() {
        for name in ["game.ewz", "game.EwZ", "game.ewiz", "game.EWIZ"] {
            assert!(is_package(Path::new(name)), "{name}");
        }
        for name in ["ewz", ".ewz", "game.ewiz.zip", "game.ewz-key", "ewz/game"] {
            assert!(!is_package(Path::new(name)), "{name}");
        }
    }

    #[test]
    fn both_extensions_work_in_local_update_sources() {
        for source in ["/game updates/game.EWZ", r"C:\game updates\game.ewiz"] {
            validate_metadata("demo.game", "Demo", "1.0.0", "run", Some(source)).unwrap();
        }
        for source in [
            "updates/game.ewz",
            r"C:\updates\.ewz",
            "/updates/game.ewiz.zip",
        ] {
            assert!(validate_metadata("demo.game", "Demo", "1.0.0", "run", Some(source)).is_err());
        }
    }

    #[test]
    fn an_unpacked_app_may_hold_any_file_its_package_lists() {
        let temporary = tempfile::tempdir().unwrap();
        let record = |path: &str| {
            fs::write(temporary.path().join(path), "x").unwrap();
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                let mode = fs::Permissions::from_mode(0o644);
                fs::set_permissions(temporary.path().join(path), mode).unwrap();
            }
            let sha256 = stream(&mut &b"x"[..], 1, &mut io::sink()).unwrap();
            serde_json::json!({"path": path, "size": 1, "sha256": sha256, "executable": false})
        };
        let files = [record(".env"), record("index.html"), record("level.ewz")];
        let build: Build = serde_json::from_value(serde_json::json!({
            "target": "web", "entry": "index.html", "files": files
        }))
        .unwrap();
        checked_build(&build, temporary.path()).unwrap();
        fs::write(temporary.path().join("extra"), "").unwrap();
        assert!(checked_build(&build, temporary.path()).is_err());
    }

    #[test]
    fn both_extensions_use_the_same_package_format() {
        let temporary = tempfile::tempdir().unwrap();
        let input = temporary.path().join("input");
        fs::create_dir(&input).unwrap();
        fs::write(input.join("index.html"), "<h1>A game</h1>").unwrap();
        let recipe = Recipe {
            id: "demo.game".into(),
            name: "Demo".into(),
            version: "1.0.0".into(),
            mode: "run".into(),
            update: None,
            sources: vec![crate::Source {
                target: "web".into(),
                root: input.clone(),
                entry: "index.html".into(),
            }],
        };
        let internal = input.join("game.ewz");
        assert!(pack(&recipe, &internal, None).is_err());
        assert!(!internal.exists());
        let new = temporary.path().join("game.EWZ");
        let legacy = temporary.path().join("game.ewiz");
        assert_eq!(
            pack(&recipe, &new, None).unwrap(),
            pack(&recipe, &legacy, None).unwrap()
        );
        assert_eq!(inspect(&new).unwrap(), inspect(&legacy).unwrap());
        let nested = input.join("nested");
        fs::create_dir(&nested).unwrap();
        for name in [".env", ".ENV.production", ".git", ".npmrc", "id_ed25519"] {
            let private = nested.join(name);
            fs::write(&private, "test fixture").unwrap();
            let error = check(&recipe).unwrap_err();
            assert!(format!("{error:#}").contains("clean export folder"));
            fs::remove_file(private).unwrap();
        }
        fs::copy(new, input.join("already-packed.ewz")).unwrap();
        assert!(check(&recipe).is_err());
    }
}

#[cfg(test)]
mod stream_tests {
    use super::*;
    use sha2::{Digest, Sha256};

    #[test]
    fn copied_bytes_and_manifest_digests_are_unchanged_across_buffer_edges() {
        for len in [0, 1, 65535, 65536, 65537, 131073] {
            let input: Vec<_> = (0..len).map(|i| (i % 251) as u8).collect();
            let mut output = Vec::new();
            let digest = stream(&mut input.as_slice(), len as u64, &mut output).unwrap();
            assert_eq!(output, input);
            assert_eq!(digest, hex::encode(Sha256::digest(&input)));
        }
    }

    #[test]
    fn a_size_mismatch_is_never_an_accepted_digest() {
        let input = vec![42; 65537];
        for size in [0, 65536, 65538] {
            assert!(stream(&mut input.as_slice(), size, &mut io::sink()).is_err());
        }
    }
}
