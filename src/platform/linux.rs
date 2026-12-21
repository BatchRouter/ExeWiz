use std::{
    fs,
    path::{Path, PathBuf},
    process::{Command, Stdio},
};

use anyhow::{Context, Result, ensure};

use super::{ignore_missing, install_launcher, launcher_path, write};
use crate::Entry;

const MIME_TYPE: &str = "application/x-exewiz";
const HANDLER: &str = "com.batchrouter.ExeWiz.desktop";
const MIME_DEFINITION: &str = r#"<?xml version="1.0" encoding="UTF-8"?>
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-exewiz">
    <comment>ExeWiz package</comment>
    <glob pattern="*.ewz" weight="80"/>
    <glob pattern="*.ewiz" weight="80"/>
  </mime-type>
</mime-info>
"#;

fn data() -> Result<PathBuf> {
    if std::env::var_os("EXEWIZ_HOME").is_some() {
        return Ok(crate::home()?.join("test-desktop"));
    }
    dirs::data_dir().context("The desktop data directory is unavailable")
}

pub(super) fn launch(entry: &Entry, env: &super::Environment) -> Result<()> {
    if entry.target == "web" {
        let mut opener = Command::new("xdg-open")
            .arg(&entry.path)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .spawn()
            .context("Could not open the game. Install xdg-utils and select a default browser")?;
        // Catch an immediate desktop refusal without waiting for a long-running browser.
        for _ in 0..15 {
            if let Some(status) = opener.try_wait()? {
                ensure!(
                    status.success(),
                    "The desktop did not open the page. Select a default web browser and try again."
                );
                return Ok(());
            }
            std::thread::sleep(std::time::Duration::from_millis(20));
        }
        std::thread::spawn(move || {
            let _ = opener.wait();
        });
    } else {
        let mut app = Command::new(&entry.path)
            .envs(env)
            .current_dir(entry.path.parent().context("The program folder is missing")?)
            .spawn()
            .context("Could not start this Linux executable. Check its runtime and filesystem permissions")?;
        std::thread::spawn(move || {
            let _ = app.wait();
        });
    }
    Ok(())
}

fn update_mime(datadir: &Path) -> Result<()> {
    let status = Command::new("update-mime-database")
        .arg(datadir.join("mime"))
        .status()
        .context("Install shared-mime-info to register the desktop file type")?;
    ensure!(
        status.success(),
        "The desktop MIME database could not be updated"
    );
    Ok(())
}

fn update_desktop(datadir: &Path) {
    // GNOME and KDE can read the entries without the optional desktop-file-utils indexer.
    let _ = Command::new("update-desktop-database")
        .arg(datadir.join("applications"))
        .status();
}

pub(super) fn register() -> Result<()> {
    ensure!(
        std::env::var_os("EXEWIZ_HOME").is_none(),
        "Desktop registration is disabled in an isolated profile"
    );
    let datadir = data()?;
    let path = install_launcher()?;
    let executable = exec_argument(&path)?;
    write(
        &datadir.join("applications").join("com.batchrouter.ExeWiz.Launcher.desktop"),
        format!("[Desktop Entry]\nType=Application\nName=ExeWiz\nExec={executable}\nTerminal=false\nCategories=Utility;\n").as_bytes(),
    )?;
    write(
        &datadir.join("applications").join(HANDLER),
        format!("[Desktop Entry]\nType=Application\nName=ExeWiz\nExec={executable} %f\nNoDisplay=true\nTerminal=false\nMimeType={MIME_TYPE};\n").as_bytes(),
    )?;
    write(
        &datadir.join("mime/packages/com.batchrouter.ExeWiz.xml"),
        MIME_DEFINITION.as_bytes(),
    )?;
    update_mime(&datadir)?;
    update_desktop(&datadir);
    let default = Command::new("xdg-mime")
        .args(["query", "default", MIME_TYPE])
        .output()
        .context("Install xdg-utils to associate ExeWiz packages with the desktop")?;
    if default.status.success() && String::from_utf8_lossy(&default.stdout).trim().is_empty() {
        let status = Command::new("xdg-mime")
            .args(["default", HANDLER, MIME_TYPE])
            .status()?;
        ensure!(
            status.success(),
            "Could not set the default ExeWiz package handler"
        );
    }
    Ok(())
}

pub(super) fn unregister() -> Result<()> {
    ensure!(
        std::env::var_os("EXEWIZ_HOME").is_none(),
        "Desktop registration is disabled in an isolated profile"
    );
    let datadir = data()?;
    ignore_missing(fs::remove_file(datadir.join("applications").join(HANDLER)))?;
    ignore_missing(fs::remove_file(
        datadir.join("mime/packages/com.batchrouter.ExeWiz.xml"),
    ))?;
    if datadir.join("mime").is_dir() {
        update_mime(&datadir)?;
    }
    // A stale xdg-mime default is ignored once its desktop entry disappears.
    update_desktop(&datadir);
    Ok(())
}

// A deb/rpm install already registered the system handler. Do not copy it
// into the user profile, where it would miss the next package upgrade.
fn menu_launcher(personal: PathBuf, system: &Path, isolated: bool) -> Result<PathBuf> {
    use std::os::unix::fs::PermissionsExt;
    let executable = |path: &Path| {
        path.metadata()
            .is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
    };
    if executable(&personal) {
        return Ok(personal);
    }
    if !isolated && executable(system) {
        return Ok(system.to_owned());
    }
    anyhow::bail!("Enable ExeWiz file integration before creating menu shortcuts")
}

pub(super) fn shortcut(id: &str, name: &str, package: &Path) -> Result<()> {
    let launcher = menu_launcher(
        launcher_path()?,
        Path::new("/usr/lib/exewiz/ExeWiz"),
        std::env::var_os("EXEWIZ_HOME").is_some(),
    )?;
    let title = name.replace('\\', "\\\\").replace(' ', "\\s");
    let executable = exec_argument(&launcher)?;
    let package = exec_argument(package)?;
    let desktop = format!(
        "[Desktop Entry]\nType=Application\nName={title}\nExec={executable} {package}\nTerminal=false\nCategories=Utility;\n"
    );
    write(&shortcut_path(id)?, desktop.as_bytes())
}

pub(super) fn remove_shortcut(id: &str) -> Result<()> {
    ignore_missing(fs::remove_file(shortcut_path(id)?))
}

fn shortcut_path(id: &str) -> Result<PathBuf> {
    Ok(data()?
        .join("applications")
        .join(format!("com.batchrouter.ExeWiz.app.{id}.desktop")))
}

// Desktop-entry escaping has two layers. The value parser runs before Exec parsing.
fn exec_argument(path: &Path) -> Result<String> {
    let path = path
        .to_str()
        .context("Desktop integration requires a UTF-8 path")?;
    ensure!(
        !path.chars().any(|character| character.is_control()),
        "The shortcut path contains a control character"
    );
    let mut quoted = String::from("\"");
    for character in path.chars() {
        match character {
            '%' => quoted.push_str("%%"),
            '"' | '$' | '\\' => {
                quoted.push_str("\\\\");
                if character == '\\' {
                    quoted.push_str("\\\\");
                } else {
                    quoted.push(character);
                }
            }
            character if character == char::from(96) => {
                quoted.push_str("\\\\");
                quoted.push(character);
            }
            _ => quoted.push(character),
        }
    }
    quoted.push('"');
    Ok(quoted)
}

pub(super) fn copy_origin(_from: &Path, _to: &Path, _downloaded: bool) -> Result<()> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn menu_uses_the_installed_handler_only_in_a_real_profile() {
        use std::os::unix::fs::PermissionsExt;
        let temp = tempfile::tempdir().unwrap();
        let personal = temp.path().join("personal");
        let system = temp.path().join("system");
        fs::write(&system, b"launcher").unwrap();
        fs::set_permissions(&system, fs::Permissions::from_mode(0o644)).unwrap();
        assert!(menu_launcher(personal.clone(), &system, false).is_err());
        fs::set_permissions(&system, fs::Permissions::from_mode(0o755)).unwrap();
        assert!(menu_launcher(personal.clone(), &system, true).is_err());
        assert_eq!(
            menu_launcher(personal.clone(), &system, false).unwrap(),
            system
        );
        fs::copy(&system, &personal).unwrap();
        assert_eq!(
            menu_launcher(personal.clone(), &system, false).unwrap(),
            personal
        );
    }

    #[test]
    fn both_extensions_share_the_mime_handler() {
        for extension in crate::package::PACKAGE_EXTENSIONS {
            assert!(MIME_DEFINITION.contains(&format!("pattern=\"*.{extension}\"")));
        }
    }

    #[test]
    fn shortcut_arguments_keep_spaces_and_escape_desktop_field_codes() {
        let path = Path::new("/a directory/100% ready/$package.ewiz");
        assert_eq!(
            exec_argument(path).unwrap(),
            "\"/a directory/100%% ready/\\\\$package.ewiz\""
        );
        assert!(exec_argument(Path::new("/control\nline.ewiz")).is_err());
    }
}
