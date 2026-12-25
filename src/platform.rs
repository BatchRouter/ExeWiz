#[cfg(any(target_os = "linux", target_os = "windows"))]
use std::path::PathBuf;
use std::{fs, io, path::Path};

use anyhow::{Context, Result, ensure};

use crate::Entry;

#[cfg(target_os = "linux")]
mod linux;
#[cfg(target_os = "macos")]
mod macos;
#[cfg(any(target_os = "macos", target_os = "windows", test))]
mod menu;
#[cfg(target_os = "windows")]
mod windows;

#[cfg(target_os = "linux")]
use linux as os;
#[cfg(target_os = "macos")]
use macos as os;
#[cfg(target_os = "windows")]
use windows as os;

/// Open a checked entry with the host's default HTML application or native launcher.
pub fn launch(entry: &Entry) -> Result<()> {
    launch_with_env(entry, &Default::default())
}

pub(crate) type Environment = std::collections::BTreeMap<String, std::ffi::OsString>;

pub(crate) fn launch_with_env(entry: &Entry, env: &Environment) -> Result<()> {
    ensure!(entry.path.is_absolute(), "The launch path must be absolute");
    let metadata = fs::symlink_metadata(&entry.path).context("The staged app is missing")?;
    ensure!(
        !metadata.file_type().is_symlink(),
        "The launch entry cannot be a symbolic link"
    );
    if entry.target == "web" {
        ensure!(
            metadata.is_file()
                && entry
                    .path
                    .extension()
                    .is_some_and(|ext| ext.eq_ignore_ascii_case("html")),
            "The browser entry must be an HTML file"
        );
    } else {
        let expected = match std::env::consts::ARCH {
            "x86_64" => "x64",
            "aarch64" => "arm64",
            _ => anyhow::bail!("This processor has no native ExeWiz target"),
        };
        ensure!(
            entry.target == format!("{}-{expected}", std::env::consts::OS),
            "This machine cannot launch {}",
            entry.target
        );
        let valid_type = if cfg!(target_os = "macos") {
            metadata.is_dir()
                && entry
                    .path
                    .extension()
                    .is_some_and(|ext| ext.eq_ignore_ascii_case("app"))
        } else {
            metadata.is_file()
        };
        ensure!(
            valid_type,
            "The native launch entry has the wrong file type"
        );
    }
    os::launch(entry, env)
}

/// Install the ExeWiz handler for the current desktop user.
pub fn register() -> Result<()> {
    os::register()
}

/// Remove the current user's association with ExeWiz where the desktop allows it.
pub fn unregister() -> Result<()> {
    os::unregister()
}

/// Create a menu shortcut pointing to the verified installed package.
pub fn shortcut(id: &str, name: &str, package: &Path) -> Result<()> {
    validate_id(id)?;
    ensure!(
        !name.trim().is_empty() && !name.chars().any(|character| character.is_control()),
        "The application display name is invalid"
    );
    let package = package
        .canonicalize()
        .context("The installed package is missing")?;
    ensure!(
        package.is_file() && crate::package::is_package(&package),
        "A shortcut must point to an existing .ewz or .ewiz file"
    );
    os::shortcut(id, name, &package)
}

pub fn remove_shortcut(id: &str) -> Result<()> {
    validate_id(id)?;
    os::remove_shortcut(id)
}

/// Preserve the package origin when making managed copies or downloading an update.
pub fn copy_origin(from: &Path, to: &Path, downloaded: bool) -> Result<()> {
    os::copy_origin(from, to, downloaded)
}

/// Carry download metadata through extraction before any native launch.
pub fn propagate_origin(package: &Path, entry: &Entry, downloaded: bool) -> Result<()> {
    copy_origin(package, &entry.path, downloaded)
}

/// Bytes this account may still write to the disk that holds a folder.
pub(crate) fn free_space(folder: &Path) -> Result<u64> {
    #[cfg(unix)]
    {
        let disk = rustix::fs::statvfs(folder)?;
        Ok(disk.f_bavail.saturating_mul(disk.f_frsize))
    }
    #[cfg(windows)]
    os::free_space(folder)
}

/// Where the default browser can read a page, if it cannot read the ExeWiz
/// profile. Browsers from a Snap or Flatpak store only see their own folders.
#[cfg(target_os = "linux")]
pub(crate) fn browser_folder() -> Option<PathBuf> {
    os::browser_folder()
}

fn validate_id(id: &str) -> Result<()> {
    ensure!(
        !id.is_empty()
            && id.len() <= 100
            && id.split('.').all(|segment| !segment.is_empty()
                && segment.bytes().all(|byte| byte.is_ascii_lowercase()
                    || byte.is_ascii_digit()
                    || byte == b'-')),
        "The application ID cannot be used in a shortcut"
    );
    Ok(())
}

#[cfg(any(target_os = "linux", target_os = "windows"))]
fn launcher_path() -> Result<PathBuf> {
    let binary = if cfg!(windows) {
        "ExeWiz.exe"
    } else {
        "ExeWiz"
    };
    Ok(crate::home()?.join("launcher").join(binary))
}

#[cfg(any(target_os = "linux", target_os = "windows"))]
fn install_launcher() -> Result<PathBuf> {
    // The CLI calls library functions too. It is not a GUI handler.
    let current = std::env::current_exe()?.canonicalize()?;
    let path = launcher_path()?;
    ensure!(
        current
            .file_name()
            .zip(path.file_name())
            .is_some_and(|(source, target)| source.eq_ignore_ascii_case(target)),
        "Open the ExeWiz desktop app to register the file handler"
    );
    if path.canonicalize().ok().as_ref() != Some(&current) {
        let parent = path.parent().context("Invalid launcher location")?;
        fs::create_dir_all(parent)?;
        let temp = tempfile::NamedTempFile::new_in(parent)?;
        fs::copy(current, temp.path()).context("Could not stage the ExeWiz launcher")?;
        temp.as_file().sync_all()?;
        temp.persist(&path)
            .context("Close other ExeWiz windows before replacing the launcher")?;
    }
    Ok(path)
}

fn write(path: &Path, contents: &[u8]) -> Result<()> {
    use std::io::Write;
    let parent = path
        .parent()
        .context("Integration file has no parent directory")?;
    fs::create_dir_all(parent)?;
    let mut temp = tempfile::NamedTempFile::new_in(parent)?;
    temp.write_all(contents)?;
    temp.as_file().sync_all()?;
    temp.persist(path)?;
    Ok(())
}

fn ignore_missing(result: io::Result<()>) -> Result<()> {
    match result {
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(()),
        result => Ok(result?),
    }
}
