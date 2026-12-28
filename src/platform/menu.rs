//! Menu entries on Windows and macOS. Both show an entry's file name, so that
//! is the app's name. ExeWiz notes which name an app got, to find it again.
use std::{
    fs,
    path::{Path, PathBuf},
};

use anyhow::{Context, Result};

use super::{ignore_missing, write};

pub(super) struct Menu {
    pub(super) folder: PathBuf,
    /// Holds one file per app with the name of its entry.
    pub(super) names: PathBuf,
    pub(super) extension: &'static str,
    /// Entries from ExeWiz 0.5 are named by app ID after this prefix.
    pub(super) id_prefix: &'static str,
}

impl Menu {
    fn path(&self, name: &str) -> PathBuf {
        self.folder.join(format!("{name}.{}", self.extension))
    }

    // The prefix keeps Windows device names, such as con, usable as IDs.
    fn note(&self, id: &str) -> PathBuf {
        self.names.join(format!("app-{id}"))
    }

    /// Where the entry of this app is, whether or not it still exists.
    fn current(&self, id: &str) -> PathBuf {
        let name = fs::read_to_string(self.note(id))
            .ok()
            .filter(|name| Path::new(name).file_name() == Some(name.as_ref()))
            .unwrap_or_else(|| format!("{}{id}", self.id_prefix));
        self.path(&name)
    }

    /// The entry an app may use: its own, or one that nothing else has.
    pub(super) fn choose(&self, id: &str, name: &str) -> Result<PathBuf> {
        let current = self.current(id);
        let name = file_name(name);
        [self.path(&name), self.path(&format!("{name} ({id})"))]
            .into_iter()
            .find(|path| *path == current || fs::symlink_metadata(path).is_err())
            .with_context(|| format!("Another file in the menu is named {name}"))
    }

    /// Note the entry that was just written and take away the app's earlier one.
    pub(super) fn keep(&self, id: &str, entry: &Path) -> Result<()> {
        let current = self.current(id);
        let name = entry.file_stem().context("The menu entry has no name")?;
        write(&self.note(id), name.as_encoded_bytes())?;
        if current != entry {
            ignore_missing(fs::remove_file(current))?;
        }
        Ok(())
    }

    pub(super) fn remove(&self, id: &str) -> Result<()> {
        ignore_missing(fs::remove_file(self.current(id)))?;
        ignore_missing(fs::remove_file(self.note(id)))
    }
}

/// An app's name as a file name that both systems accept.
fn file_name(name: &str) -> String {
    let allowed = |c: char| {
        if c.is_control() || r#"<>:"/\|?*"#.contains(c) {
            ' '
        } else {
            c
        }
    };
    let clean: String = name.chars().map(allowed).collect();
    let mut clean = clean.split_whitespace().collect::<Vec<_>>().join(" ");
    // Leaves room for the longest app ID in a name of 255 bytes.
    while clean.len() > 120 {
        clean.pop();
    }
    let clean = clean.trim_matches(['.', ' ']);
    let stem = clean.split('.').next().unwrap_or_default().trim_end();
    let device = stem.is_ascii() && crate::package::portable_path(&stem.replace('~', "-")).is_err();
    if stem.is_empty() || device {
        format!("App {clean}").trim_end().to_owned()
    } else {
        clean.to_owned()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn menu(root: &Path) -> Menu {
        let folder = root.join("menu");
        fs::create_dir(&folder).unwrap();
        Menu {
            folder,
            names: root.join("names"),
            extension: "lnk",
            id_prefix: "app-",
        }
    }

    fn add(menu: &Menu, id: &str, name: &str) -> PathBuf {
        let entry = menu.choose(id, name).unwrap();
        fs::write(&entry, id).unwrap();
        menu.keep(id, &entry).unwrap();
        entry
    }

    #[test]
    fn an_entry_has_the_name_of_its_app() {
        let temp = tempfile::tempdir().unwrap();
        let menu = menu(temp.path());
        let old = menu.folder.join("app-org.example.notes.lnk");
        fs::write(&old, "").unwrap();
        let entry = add(&menu, "org.example.notes", "My Notes");
        assert_eq!(entry, menu.folder.join("My Notes.lnk"));
        assert!(!old.exists());
        // Installing again keeps the entry.
        assert_eq!(add(&menu, "org.example.notes", "My Notes"), entry);
        menu.remove("org.example.notes").unwrap();
        assert_eq!(fs::read_dir(&menu.folder).unwrap().count(), 0);
        assert_eq!(fs::read_dir(&menu.names).unwrap().count(), 0);
        menu.remove("org.example.notes").unwrap();
    }

    #[test]
    fn two_apps_with_one_name_get_an_entry_each() {
        let temp = tempfile::tempdir().unwrap();
        let menu = menu(temp.path());
        let first = add(&menu, "org.example.notes", "Notes");
        let second = add(&menu, "com.other.notes", "Notes");
        assert_eq!(second, menu.folder.join("Notes (com.other.notes).lnk"));
        menu.remove("org.example.notes").unwrap();
        assert!(!first.exists());
        assert_eq!(fs::read_to_string(second).unwrap(), "com.other.notes");
    }

    #[test]
    fn a_name_becomes_a_file_name_that_windows_and_macos_accept() {
        for (name, expected) in [
            ("Tom & Jerry", "Tom & Jerry"),
            ("Räkna: kvitton/2026?", "Räkna kvitton 2026"),
            (r"..\..\Startup\x", "Startup x"),
            ("Con", "App Con"),
            ("nul.txt", "App nul.txt"),
            ("...", "App"),
            ("Version 2.", "Version 2"),
        ] {
            assert_eq!(file_name(name), expected, "{name}");
            assert_eq!(file_name(expected), expected);
        }
        assert!(file_name(&"å".repeat(80)).len() <= 120);
    }
}
