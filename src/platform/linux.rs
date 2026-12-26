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
const MENU_ENTRY: &str = "com.batchrouter.ExeWiz.Launcher.desktop";
/// Where the .deb and .rpm packages put ExeWiz.
const SYSTEM: &str = "/usr/lib/exewiz/ExeWiz";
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

pub(super) fn browser_folder() -> Option<PathBuf> {
    if std::env::var_os("EXEWIZ_HOME").is_some() {
        return None;
    }
    let handler = Command::new("xdg-mime")
        .args(["query", "default", "text/html"])
        .output()
        .ok()?;
    let handler = String::from_utf8(handler.stdout).ok()?;
    let handler = Path::new(handler.trim()).file_name()?;
    let home = dirs::home_dir()?;
    let system = std::env::var("XDG_DATA_DIRS").unwrap_or_default();
    // The first entry with this name is the one the desktop uses.
    std::iter::once(dirs::data_dir()?)
        .chain(std::env::split_paths(&system))
        .chain(["/usr/local/share", "/usr/share"].map(PathBuf::from))
        .map(|folder| folder.join("applications").join(handler))
        .find(|entry| entry.is_file())
        .and_then(|entry| store_folder(&entry, &home))
}

/// The folder of the browser that a desktop entry starts, if a store runs it.
fn store_folder(entry: &Path, home: &Path) -> Option<PathBuf> {
    let entry = fs::read_to_string(entry).ok()?;
    let value = |key: &str| {
        entry
            .lines()
            .find_map(|line| line.strip_prefix(key)?.strip_prefix('='))
            .map(str::trim)
            .filter(|name| !name.is_empty() && !name.contains('/') && !name.starts_with('.'))
    };
    let folder = if let Some(snap) = value("X-SnapInstanceName") {
        home.join("snap").join(snap).join("common")
    } else {
        home.join(".var/app").join(value("X-Flatpak")?).join("data")
    };
    Some(folder.join("ExeWiz"))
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
    if std::env::current_exe()?.canonicalize()? == Path::new(SYSTEM) {
        // The package has its own entries. Personal ones would hide them and
        // keep opening files with this version after an upgrade.
        remove_entries(&datadir)?;
        ignore_missing(fs::remove_file(launcher_path()?))?;
    } else {
        let executable = exec_argument(&install_launcher()?)?;
        write(
            &datadir.join("applications").join(MENU_ENTRY),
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
    }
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
    remove_entries(&datadir)?;
    // A stale xdg-mime default is ignored once its desktop entry disappears.
    update_desktop(&datadir);
    Ok(())
}

fn remove_entries(datadir: &Path) -> Result<()> {
    for entry in [HANDLER, MENU_ENTRY] {
        ignore_missing(fs::remove_file(datadir.join("applications").join(entry)))?;
    }
    let definition = datadir.join("mime/packages/com.batchrouter.ExeWiz.xml");
    if definition.exists() {
        fs::remove_file(definition)?;
        update_mime(datadir)?;
    }
    Ok(())
}

// A copy from a deb or rpm package gets upgrades, a personal copy does not.
fn menu_launcher(personal: PathBuf, system: &Path, isolated: bool) -> Result<PathBuf> {
    use std::os::unix::fs::PermissionsExt;
    let executable = |path: &Path| {
        path.metadata()
            .is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
    };
    if !isolated && executable(system) {
        return Ok(system.to_owned());
    }
    if executable(&personal) {
        return Ok(personal);
    }
    anyhow::bail!("Enable ExeWiz file integration before creating menu shortcuts")
}

pub(super) fn shortcut(id: &str, name: &str, package: &Path) -> Result<()> {
    let launcher = menu_launcher(
        launcher_path()?,
        Path::new(SYSTEM),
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
            system
        );
        fs::remove_file(&system).unwrap();
        assert_eq!(
            menu_launcher(personal.clone(), &system, false).unwrap(),
            personal
        );
    }

    #[test]
    fn a_browser_from_a_store_gets_pages_in_its_own_folder() {
        let temp = tempfile::tempdir().unwrap();
        let home = temp.path();
        let entry = home.join("browser.desktop");
        for (line, expected) in [
            (
                "X-SnapInstanceName=firefox",
                Some("snap/firefox/common/ExeWiz"),
            ),
            (
                "X-Flatpak=org.mozilla.firefox",
                Some(".var/app/org.mozilla.firefox/data/ExeWiz"),
            ),
            ("X-Flatpak=../../x", None),
            ("Exec=firefox %u", None),
        ] {
            fs::write(&entry, format!("[Desktop Entry]\nName=Browser\n{line}\n")).unwrap();
            assert_eq!(
                store_folder(&entry, home),
                expected.map(|path| home.join(path)),
                "{line}"
            );
        }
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
