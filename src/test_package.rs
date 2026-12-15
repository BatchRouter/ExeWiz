//! Verify a package and stage each of its builds without executing it.

use crate::{Info, package};
use anyhow::{Context, Result, ensure};
use serde::Serialize;
use std::fs;
use std::path::{Component, Path};

/// The verified package metadata and the successful staging check for each build.
#[derive(Clone, Debug, Serialize)]
pub struct TestReport {
    pub info: Info,
    pub results: Vec<TestTarget>,
}

/// One build after extraction and filesystem verification.
#[derive(Clone, Debug, Serialize)]
pub struct TestTarget {
    pub target: String,
    /// Relative to the build root, with slash-separated components.
    pub entry: String,
    pub files: usize,
    /// Total uncompressed bytes in regular files.
    pub bytes: u64,
}

/// Verify the manifest and all payloads, then stage and recheck each build.
///
/// Each build is extracted to a private temporary directory and removed before
/// the next starts. This checks package integrity and local staging. To verify
/// runtime compatibility, run the app on its intended operating system.
pub fn test_package(path: &Path) -> Result<TestReport> {
    let info =
        package::inspect(path).with_context(|| format!("Verify package {}", path.display()))?;
    let results = info
        .targets
        .iter()
        .map(|target| {
            test_target(path, &info.digest, target)
                .with_context(|| format!("Test {target} payload"))
        })
        .collect::<Result<_>>()?;

    Ok(TestReport { info, results })
}

fn test_target(path: &Path, digest: &str, target: &str) -> Result<TestTarget> {
    let temporary = tempfile::Builder::new()
        .prefix("ewiz-test-")
        .tempdir()
        .context("Create a private temporary test directory")?;
    let staged = test_staged(path, digest, target, &temporary.path().join("payload"));
    let cleanup = temporary.close().context("Remove temporary test files");

    match (staged, cleanup) {
        (Ok(result), Ok(())) => Ok(result),
        (Ok(_), Err(error)) | (Err(error), Ok(())) => Err(error),
        (Err(error), Err(cleanup_error)) => Err(error.context(format!(
            "Temporary file cleanup also failed: {cleanup_error:#}"
        ))),
    }
}

fn test_staged(path: &Path, digest: &str, target: &str, directory: &Path) -> Result<TestTarget> {
    package::extract(path, digest, target, directory).context("Stage the verified build")?;
    let entry = package::checked_runtime(path, digest, target, directory)
        .context("Compare the staged files against the verified manifest")?;
    crate::verify_portable(target, &entry.path)?;
    let relative = entry
        .path
        .strip_prefix(directory)
        .context("Entry is outside the staged build")?;
    let entry = relative
        .components()
        .map(|component| match component {
            Component::Normal(name) => name.to_str().context("Entry name is not UTF-8"),
            _ => anyhow::bail!("Entry has an unexpected path component"),
        })
        .collect::<Result<Vec<_>>>()?
        .join("/");
    let (files, bytes) = count_files(directory).context("Measure the staged files")?;

    Ok(TestTarget {
        target: target.to_owned(),
        entry,
        files,
        bytes,
    })
}

fn count_files(directory: &Path) -> Result<(usize, u64)> {
    let mut files = 0;
    let mut bytes = 0;
    for item in fs::read_dir(directory)? {
        let item = item?;
        let file_type = item.file_type()?;
        if file_type.is_dir() {
            let (nested_files, nested_bytes) = count_files(&item.path())?;
            files += nested_files;
            bytes += nested_bytes;
        } else {
            ensure!(file_type.is_file(), "Unexpected staged file type");
            files += 1;
            bytes += item.metadata()?.len();
        }
    }
    Ok((files, bytes))
}
