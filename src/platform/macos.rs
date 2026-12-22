use std::{
    ffi::OsStr,
    fs,
    os::unix::fs::symlink,
    path::{Path, PathBuf},
    process::Command,
    time::{SystemTime, UNIX_EPOCH},
};

use anyhow::{Context, Result, ensure};

use super::ignore_missing;
use crate::Entry;

const BUNDLE_ID: &str = "com.batchrouter.ExeWiz";
const BUNDLE_NAME: &str = "ExeWiz.app";
const LSREGISTER: &str = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister";
const QUARANTINE: &str = "com.apple.quarantine";

pub(super) fn launch(entry: &Entry, env: &super::Environment) -> Result<()> {
    // LaunchServices opens .app bundles and invokes the system's normal security checks.
    let mut command = Command::new("/usr/bin/open");
    if !env.is_empty()
        && let Some(home) = std::env::var_os("EXEWIZ_HOME")
    {
        let mut pair = std::ffi::OsString::from("EXEWIZ_HOME=");
        pair.push(home);
        command.arg("--env").arg(pair);
    }
    for (name, value) in env {
        let mut pair = std::ffi::OsString::from(format!("{name}="));
        pair.push(value);
        command.arg("--env").arg(pair);
    }
    let output = command.arg(&entry.path).output()?;
    ensure!(
        output.status.success(),
        "macOS could not open this app. {}",
        String::from_utf8_lossy(&output.stderr).trim()
    );
    Ok(())
}

pub(super) fn register() -> Result<()> {
    require_real_profile()?;
    let source = std::env::current_exe()?.canonicalize()?;
    let bundle = source
        .ancestors()
        .find(|path| {
            path.extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("app"))
        })
        .context("Run the packaged ExeWiz.app to enable Finder integration")?;
    verify_bundle(bundle)?;
    ensure!(
        supports_current_extension(bundle)?,
        "Install the current ExeWiz.app bundle to enable .ewz files in Finder"
    );
    let installed = applications()?.join(BUNDLE_NAME);
    let existing = installed.try_exists()?;
    if existing {
        ensure!(
            !fs::symlink_metadata(&installed)?.file_type().is_symlink(),
            "Choose a regular Applications folder for ExeWiz"
        );
        verify_bundle(&installed)?;
        if supports_current_extension(&installed)?
            && bundle_version(&installed)? >= bundle_version(bundle)?
        {
            return register_bundle(&installed);
        }
    }
    install_bundle(bundle, &installed, existing)
}

fn register_bundle(bundle: &Path) -> Result<()> {
    let status = Command::new(LSREGISTER).arg("-f").arg(bundle).status()?;
    ensure!(status.success(), "Finder could not register ExeWiz.app");
    Ok(())
}

fn bundle_version(bundle: &Path) -> Result<semver::Version> {
    let info = Command::new("/usr/libexec/PlistBuddy")
        .args(["-c", "Print :CFBundleShortVersionString"])
        .arg(bundle.join("Contents/Info.plist"))
        .output()?;
    ensure!(
        info.status.success(),
        "Cannot read the ExeWiz bundle version"
    );
    Ok(semver::Version::parse(
        std::str::from_utf8(&info.stdout)?.trim(),
    )?)
}

fn supports_current_extension(bundle: &Path) -> Result<bool> {
    let extensions = Command::new("/usr/libexec/PlistBuddy")
        .args([
            "-c",
            "Print :UTExportedTypeDeclarations:0:UTTypeTagSpecification:public.filename-extension",
        ])
        .arg(bundle.join("Contents/Info.plist"))
        .output()?;
    Ok(extensions.status.success()
        && String::from_utf8_lossy(&extensions.stdout)
            .lines()
            .any(|line| {
                line.trim()
                    .eq_ignore_ascii_case(crate::package::PRIMARY_EXTENSION)
            }))
}

// Keep an older launcher available for recovery until Finder accepts its replacement.
fn install_bundle(source: &Path, installed: &Path, replacing: bool) -> Result<()> {
    let parent = installed
        .parent()
        .context("The Applications folder is invalid")?;
    fs::create_dir_all(parent)?;
    let staging = tempfile::tempdir_in(parent)?;
    let copy = staging.path().join(BUNDLE_NAME);
    let status = Command::new("/usr/bin/ditto")
        .arg(source)
        .arg(&copy)
        .status()?;
    ensure!(
        status.success(),
        "macOS could not copy the signed ExeWiz bundle"
    );
    verify_bundle(&copy)?;

    let backup = staging.path().join("Previous ExeWiz.app");
    if replacing {
        fs::rename(installed, &backup)
            .context("Could not move the older launcher for replacement")?;
    }
    let result = match fs::rename(&copy, installed) {
        Ok(()) => register_bundle(installed),
        Err(error) => Err(error).context("Could not install ExeWiz.app"),
    };
    if let Err(error) = result {
        if replacing {
            let restore = || -> Result<()> {
                if installed.try_exists()? {
                    fs::rename(installed, &copy)?;
                }
                fs::rename(&backup, installed)?;
                Ok(())
            };
            if let Err(restore_error) = restore() {
                let preserved = staging.keep();
                anyhow::bail!(
                    "Could not install or restore ExeWiz. Previous bundle kept in {}. Install error {error:#}. Restore error {restore_error:#}",
                    preserved.display()
                );
            }
            let _ = register_bundle(installed);
        }
        return Err(error);
    }
    Ok(())
}

pub(super) fn unregister() -> Result<()> {
    require_real_profile()?;
    let installed = applications()?.join(BUNDLE_NAME);
    if !installed.exists() {
        return Ok(());
    }
    verify_bundle(&installed)?;
    let status = Command::new(LSREGISTER)
        .arg("-u")
        .arg(&installed)
        .status()?;
    ensure!(status.success(), "Finder could not unregister ExeWiz.app");
    Ok(())
}

fn verify_bundle(path: &Path) -> Result<()> {
    let identifier = Command::new("/usr/libexec/PlistBuddy")
        .args(["-c", "Print :CFBundleIdentifier"])
        .arg(path.join("Contents/Info.plist"))
        .output()?;
    ensure!(
        identifier.status.success()
            && String::from_utf8_lossy(&identifier.stdout).trim() == BUNDLE_ID,
        "An existing application does not belong to ExeWiz"
    );
    Ok(())
}

fn applications() -> Result<PathBuf> {
    Ok(dirs::home_dir()
        .context("The user's home folder is unavailable")?
        .join("Applications"))
}

pub(super) fn shortcut(id: &str, _name: &str, package: &Path) -> Result<()> {
    require_real_profile()?;
    // The disk image directs users to /Applications. Explicit registration
    // also supports a bundle in the user's own Applications directory.
    let personal = applications()?.join(BUNDLE_NAME);
    let system = Path::new("/Applications").join(BUNDLE_NAME);
    ensure!(
        [personal, system].iter().any(|bundle| {
            bundle.join("Contents/MacOS/ExeWiz").is_file() && verify_bundle(bundle).is_ok()
        }),
        "Enable ExeWiz file integration before creating Applications shortcuts"
    );
    let path = shortcut_path(id)?;
    let parent = path
        .parent()
        .context("The Applications shortcuts folder is invalid")?;
    fs::create_dir_all(parent)?;
    match fs::symlink_metadata(&path) {
        Ok(info) => {
            ensure!(
                info.file_type().is_symlink(),
                "An existing file uses this ExeWiz shortcut name"
            );
            if fs::read_link(&path)? == package {
                return Ok(());
            }
        }
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
        Err(err) => return Err(err.into()),
    }
    let staging = tempfile::tempdir_in(parent)?;
    let replacement = staging.path().join("app.ewiz");
    symlink(package, &replacement)?;
    fs::rename(replacement, path)?;
    Ok(())
}

pub(super) fn remove_shortcut(id: &str) -> Result<()> {
    if std::env::var_os("EXEWIZ_HOME").is_some() {
        return Ok(());
    }
    let path = shortcut_path(id)?;
    if let Ok(info) = fs::symlink_metadata(&path) {
        ensure!(
            info.file_type().is_symlink(),
            "An existing file uses this ExeWiz shortcut name"
        );
    }
    ignore_missing(fs::remove_file(path))
}

fn require_real_profile() -> Result<()> {
    ensure!(
        std::env::var_os("EXEWIZ_HOME").is_none(),
        "Finder integration is unavailable with an isolated ExeWiz profile"
    );
    Ok(())
}

fn shortcut_path(id: &str) -> Result<PathBuf> {
    Ok(applications()?
        .join("ExeWiz Apps")
        .join(format!("{id}.ewiz")))
}

pub(super) fn copy_origin(from: &Path, to: &Path, downloaded: bool) -> Result<()> {
    let quarantine = if downloaded {
        let timestamp = SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs();
        hex::encode(format!("0081;{timestamp:x};ExeWiz;"))
    } else {
        let attributes = Command::new("/usr/bin/xattr").arg(from).output()?;
        ensure!(
            attributes.status.success(),
            "Could not read the file's macOS quarantine state"
        );
        if !String::from_utf8_lossy(&attributes.stdout)
            .lines()
            .any(|name| name == QUARANTINE)
        {
            return Ok(());
        }
        let value = Command::new("/usr/bin/xattr")
            .args(["-px", QUARANTINE])
            .arg(from)
            .output()?;
        ensure!(
            value.status.success(),
            "Could not read the file's macOS quarantine metadata"
        );
        let value = String::from_utf8(value.stdout)?;
        value.split_ascii_whitespace().collect()
    };
    let written = Command::new("/usr/bin/xattr")
        .args([
            OsStr::new("-wx"),
            OsStr::new(QUARANTINE),
            OsStr::new(&quarantine),
        ])
        .arg(to)
        .output()?;
    ensure!(
        written.status.success(),
        "Could not preserve macOS quarantine. {}",
        String::from_utf8_lossy(&written.stderr).trim()
    );
    Ok(())
}
