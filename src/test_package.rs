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
    let mut results = Vec::with_capacity(info.targets.len());
    package::test_builds(path, &info.digest, |directory, entry| {
        results.push(test_staged(directory, entry)?);
        Ok(())
    })?;
    Ok(TestReport { info, results })
}

fn test_staged(directory: &Path, entry: crate::Entry) -> Result<TestTarget> {
    crate::verify_portable(&entry.target, &entry.path)?;
    let target = entry.target;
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
        target,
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

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Recipe, Source};

    #[test]
    fn staging_is_bound_to_the_inspected_path_and_always_cleans_up() {
        let home = tempfile::tempdir().unwrap();
        let root = home.path().join("input");
        fs::create_dir(&root).unwrap();
        fs::write(root.join("index.html"), "<h1>fixture</h1>").unwrap();
        let mut recipe = Recipe {
            id: "org.test.web".into(),
            name: "Fixture".into(),
            version: "1.0.0".into(),
            mode: "run".into(),
            update: None,
            sources: vec![Source {
                target: "web".into(),
                root,
                entry: "index.html".into(),
            }],
        };
        let path = home.path().join("app.ewz");
        let digest = package::pack(&recipe, &path, None).unwrap().digest;
        let mut staged = None;
        let failed = package::test_builds(&path, &digest, |dir, entry| {
            assert_eq!(fs::read(entry.path)?, b"<h1>fixture</h1>");
            #[cfg(unix)]
            {
                use std::os::unix::fs::PermissionsExt;
                assert_eq!(dir.metadata()?.permissions().mode() & 0o077, 0);
            }
            staged = Some(dir.to_owned());
            anyhow::bail!("fixture check failed")
        });
        assert!(format!("{:#}", failed.unwrap_err()).contains("fixture check failed"));
        assert!(!staged.unwrap().exists());

        let replacement = home.path().join("replacement.ewz");
        recipe.version = "1.0.1".into();
        package::pack(&recipe, &replacement, None).unwrap();
        let mut visited = false;
        let changed = package::test_builds(&path, &digest, |_, _| {
            fs::rename(&path, home.path().join("previous.ewz"))?;
            fs::rename(&replacement, &path)?;
            visited = true;
            Ok(())
        });
        assert!(visited);
        assert!(
            changed
                .unwrap_err()
                .to_string()
                .contains("changed since review")
        );
        assert!(package::test_builds(&path, &digest, |_, _| panic!("unapproved build")).is_err());
    }
}
