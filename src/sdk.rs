//! Versioned local application services for approved ExeWiz payloads.
use crate::{Entry, Info};
use anyhow::{Context, Result, ensure};
use clap::{Args, Subcommand, ValueEnum};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::fs;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};

pub const VERSION: &str = "1";
const SAVE_LIMIT: usize = 1024 * 1024;
const SETTINGS_LIMIT: usize = 64 * 1024;
const ENV_KEYS: &[&str] = &[
    "EXEWIZ_SDK_VERSION",
    "EXEWIZ_APP_ID",
    "EXEWIZ_APP_NAME",
    "EXEWIZ_APP_VERSION",
    "EXEWIZ_APP_MODE",
    "EXEWIZ_APP_TARGET",
    "EXEWIZ_APP_ROOT",
    "EXEWIZ_DATA_DIR",
    "EXEWIZ_CONFIG_DIR",
    "EXEWIZ_SAVE_DIR",
    "EXEWIZ_CACHE_DIR",
];

/// Prepare the child environment without modifying the launcher's environment.
pub fn environment(info: &Info, entry: &Entry) -> Result<BTreeMap<String, OsString>> {
    ensure!(
        entry.path.is_absolute(),
        "The application entry must be absolute"
    );
    let app_root = entry
        .path
        .parent()
        .context("The application entry has no parent")?;
    let paths = app_paths(&info.id)?;
    let fields = [
        OsString::from(VERSION),
        OsString::from(&info.id),
        OsString::from(&info.name),
        OsString::from(&info.version),
        OsString::from(&info.mode),
        OsString::from(&entry.target),
        app_root.as_os_str().to_owned(),
        paths.data.into_os_string(),
        paths.config.into_os_string(),
        paths.saves.into_os_string(),
        paths.cache.into_os_string(),
    ];
    Ok(ENV_KEYS
        .iter()
        .map(|name| (*name).to_owned())
        .zip(fields)
        .collect())
}

/// Read a UTF-8 save from the same directory available to a native app.
pub fn read_save(env: &BTreeMap<String, OsString>, slot: &str) -> Result<Option<String>> {
    let path = save_path(env, slot)?;
    read_bounded(&path, SAVE_LIMIT)?
        .map(|bytes| String::from_utf8(bytes).context("The save is not UTF-8 text"))
        .transpose()
}

/// Replace a UTF-8 save with a bounded, atomic write.
pub fn write_save(env: &BTreeMap<String, OsString>, slot: &str, value: &str) -> Result<()> {
    let path = save_path(env, slot)?;
    write_atomic(&path, value.as_bytes(), SAVE_LIMIT)
}

struct Paths {
    data: PathBuf,
    config: PathBuf,
    saves: PathBuf,
    cache: PathBuf,
}

fn app_paths(id: &str) -> Result<Paths> {
    ensure!(
        !id.is_empty()
            && id.len() <= 100
            && id.split('.').all(|part| {
                part.starts_with(|c: char| c.is_ascii_lowercase() || c.is_ascii_digit())
                    && part
                        .bytes()
                        .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'-')
            }),
        "Invalid ExeWiz application ID"
    );
    let root = private_dir(&crate::home()?, "sdk")?;
    let apps = private_dir(&root, "apps")?;
    let app = private_dir(&apps, &hex::encode(Sha256::digest(id.as_bytes())))?;
    Ok(Paths {
        data: private_dir(&app, "data")?,
        config: private_dir(&app, "config")?,
        saves: private_dir(&app, "saves")?,
        cache: private_dir(&app, "cache")?,
    })
}

fn private_dir(parent: &Path, name: &str) -> Result<PathBuf> {
    let path = parent.join(name);
    let mut builder = fs::DirBuilder::new();
    builder.recursive(false);
    #[cfg(unix)]
    {
        use std::os::unix::fs::DirBuilderExt;
        builder.mode(0o700);
    }
    match builder.create(&path) {
        Ok(()) => (),
        Err(error) if error.kind() == io::ErrorKind::AlreadyExists => (),
        Err(error) => return Err(error).with_context(|| format!("Create {}", path.display())),
    }
    let metadata = fs::symlink_metadata(&path)?;
    ensure!(
        metadata.is_dir() && !is_redirect(&metadata) && path.canonicalize()? == path,
        "An ExeWiz SDK directory was redirected"
    );
    Ok(path)
}

fn is_redirect(metadata: &fs::Metadata) -> bool {
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        // Reject junctions and other reparse points as well as symlinks.
        metadata.file_attributes() & 0x400 != 0
    }
    #[cfg(not(windows))]
    {
        metadata.file_type().is_symlink()
    }
}

fn app_env() -> BTreeMap<String, OsString> {
    ENV_KEYS
        .iter()
        .filter_map(|&name| std::env::var_os(name).map(|value| (name.to_owned(), value)))
        .collect()
}

fn field<'a>(env: &'a BTreeMap<String, OsString>, name: &str) -> Result<&'a str> {
    env.get(name)
        .and_then(|value| value.to_str())
        .with_context(|| format!("Missing or invalid {name}. Open the application through ExeWiz."))
}

fn app_id(env: &BTreeMap<String, OsString>) -> Result<&str> {
    ensure!(
        field(env, "EXEWIZ_SDK_VERSION")? == VERSION,
        "Unsupported ExeWiz SDK version"
    );
    field(env, "EXEWIZ_APP_ID")
}

fn slot_name(slot: &str) -> Result<&str> {
    ensure!(
        !slot.is_empty()
            && slot.len() <= 64
            && slot.starts_with(
                |character: char| character.is_ascii_lowercase() || character.is_ascii_digit()
            )
            && slot.bytes().all(|byte| byte.is_ascii_lowercase()
                || byte.is_ascii_digit()
                || byte == b'-'
                || byte == b'_'),
        "Use a save slot of 1–64 lowercase letters, digits, hyphens or underscores"
    );
    Ok(slot)
}

fn save_path(env: &BTreeMap<String, OsString>, slot: &str) -> Result<PathBuf> {
    let slot = slot_name(slot)?;
    let paths = app_paths(app_id(env)?)?;
    Ok(paths.saves.join(format!("slot-{slot}.txt")))
}

fn regular(path: &Path) -> Result<bool> {
    match fs::symlink_metadata(path) {
        Ok(meta) => {
            ensure!(
                meta.is_file() && !is_redirect(&meta),
                "Expected a regular SDK file at {}",
                path.display()
            );
            Ok(true)
        }
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(false),
        Err(error) => Err(error.into()),
    }
}

fn read_limited(input: impl Read, limit: usize) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    input.take(limit as u64 + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= limit, "SDK data exceeds {limit} bytes");
    Ok(bytes)
}

fn read_bounded(path: &Path, limit: usize) -> Result<Option<Vec<u8>>> {
    if !regular(path)? {
        return Ok(None);
    }
    Ok(Some(read_limited(fs::File::open(path)?, limit)?))
}

fn write_atomic(path: &Path, bytes: &[u8], limit: usize) -> Result<()> {
    ensure!(bytes.len() <= limit, "SDK data exceeds {limit} bytes");
    regular(path)?;
    let mut temporary =
        tempfile::NamedTempFile::new_in(path.parent().context("Missing SDK directory")?)?;
    temporary.write_all(bytes)?;
    temporary.as_file().sync_all()?;
    temporary
        .persist(path)
        .with_context(|| format!("Replace {}", path.display()))?;
    Ok(())
}

#[derive(Args, Debug)]
pub struct Sdk {
    #[command(subcommand)]
    command: Operation,
}

#[derive(Subcommand, Debug)]
enum Operation {
    /// Print SDK version, app metadata and paths as JSON.
    Info,
    /// Read or change this app's local JSON settings.
    Settings {
        #[command(subcommand)]
        command: Setting,
    },
    /// Read or write a UTF-8 save slot. Write reads from stdin.
    Save {
        #[command(subcommand)]
        command: Save,
    },
    /// Show a local file dialog. Prints the selected path or JSON null.
    Dialog {
        #[arg(value_enum)]
        kind: Dialog,
    },
    /// Read or write clipboard text. Write reads from stdin.
    Clipboard {
        #[arg(value_enum)]
        action: Clipboard,
    },
    /// Show a local informational message box and wait for dismissal.
    Message {
        text: String,
        #[arg(long, default_value = "ExeWiz")]
        title: String,
    },
}

#[derive(Subcommand, Debug)]
enum Setting {
    Get { key: String },
    Set { key: String, value: String },
    Remove { key: String },
}

#[derive(Subcommand, Debug)]
enum Save {
    Read { slot: String },
    Write { slot: String },
}

#[derive(Clone, Copy, Debug, ValueEnum)]
enum Dialog {
    Open,
    Save,
    Folder,
}

#[derive(Clone, Copy, Debug, ValueEnum)]
enum Clipboard {
    Read,
    Write,
}

impl Sdk {
    pub fn run(self) -> Result<()> {
        match self.command {
            Operation::Dialog { kind } => dialog(kind),
            Operation::Clipboard { action } => clipboard(action),
            Operation::Message { text, title } => message(&text, &title),
            Operation::Info => {
                let env = app_env();
                app_id(&env)?;
                let fields: BTreeMap<_, _> = env
                    .into_iter()
                    .map(|(key, value)| {
                        let value = value.into_string().map_err(|_| {
                            anyhow::anyhow!("{key} cannot be represented in UTF-8 JSON")
                        })?;
                        Ok((key, value))
                    })
                    .collect::<Result<_>>()?;
                println!("{}", serde_json::to_string_pretty(&fields)?);
                Ok(())
            }
            Operation::Settings { command } => settings(&app_env(), command),
            Operation::Save { command } => match command {
                Save::Read { slot } => {
                    let value = read_save(&app_env(), &slot)?.context("No such save slot")?;
                    io::stdout().lock().write_all(value.as_bytes())?;
                    Ok(())
                }
                Save::Write { slot } => {
                    let bytes = read_limited(io::stdin().lock(), SAVE_LIMIT)?;
                    let value = String::from_utf8(bytes).context("The save must be UTF-8 text")?;
                    write_save(&app_env(), &slot, &value)
                }
            },
        }
    }
}

fn settings(env: &BTreeMap<String, OsString>, command: Setting) -> Result<()> {
    let paths = app_paths(app_id(env)?)?;
    let path = paths.config.join("settings.json");
    // All SDK settings changes share a lock. Atomic replacement keeps readers
    // safe if an editor exits before completing its write.
    let lock_path = paths.config.join("settings.lock");
    regular(&lock_path)?;
    let lock = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(lock_path)?;
    lock.lock()?;
    let mut object: serde_json::Map<String, serde_json::Value> =
        match read_bounded(&path, SETTINGS_LIMIT)? {
            Some(bytes) => serde_json::from_slice(&bytes).context("Invalid SDK settings JSON")?,
            None => serde_json::Map::new(),
        };
    let key = match &command {
        Setting::Get { key } | Setting::Set { key, .. } | Setting::Remove { key } => key,
    };
    let key = slot_name(key)?;
    match &command {
        Setting::Get { .. } => {
            let value = object.get(key).unwrap_or(&serde_json::Value::Null);
            println!("{}", serde_json::to_string(value)?);
            return Ok(());
        }
        Setting::Set { value, .. } => {
            ensure!(
                value.len() <= SETTINGS_LIMIT,
                "Setting exceeds {SETTINGS_LIMIT} bytes"
            );
            let parsed = serde_json::from_str(value).context("Expected a JSON setting value")?;
            object.insert(key.into(), parsed);
        }
        Setting::Remove { .. } => {
            object.remove(key);
        }
    }
    write_atomic(&path, &serde_json::to_vec_pretty(&object)?, SETTINGS_LIMIT)
}

#[cfg(feature = "desktop")]
fn dialog(kind: Dialog) -> Result<()> {
    native_desktop_env()?;
    let dialog = rfd::FileDialog::new().set_title("ExeWiz");
    let chosen = match kind {
        Dialog::Open => dialog.pick_file(),
        Dialog::Save => dialog.save_file(),
        Dialog::Folder => dialog.pick_folder(),
    };
    let value = chosen
        .map(|path| {
            path.into_os_string().into_string().map_err(|_| {
                anyhow::anyhow!("The selected path is not representable in UTF-8 JSON")
            })
        })
        .transpose()?;
    println!("{}", serde_json::to_string(&value)?);
    Ok(())
}

#[cfg(not(feature = "desktop"))]
fn dialog(_: Dialog) -> Result<()> {
    anyhow::bail!("Native file dialogs require an ExeWiz build with desktop support")
}

#[cfg(feature = "desktop")]
fn native_desktop_env() -> Result<()> {
    let env = app_env();
    app_id(&env)?;
    ensure!(
        crate::package::NATIVE_TARGETS.contains(&field(&env, "EXEWIZ_APP_TARGET")?),
        "Desktop SDK services are available to native apps launched through ExeWiz"
    );
    Ok(())
}

#[cfg(feature = "desktop")]
fn clipboard(action: Clipboard) -> Result<()> {
    native_desktop_env()?;
    match action {
        Clipboard::Read => {
            let mut clipboard = arboard::Clipboard::new().context("Open the desktop clipboard")?;
            let value = clipboard
                .get_text()
                .context("Read text from the clipboard")?;
            ensure!(
                value.len() <= SAVE_LIMIT,
                "Clipboard text exceeds {SAVE_LIMIT} bytes"
            );
            io::stdout().lock().write_all(value.as_bytes())?;
        }
        Clipboard::Write => {
            let bytes = read_limited(io::stdin().lock(), SAVE_LIMIT)?;
            let value =
                String::from_utf8(bytes).context("The clipboard input must be UTF-8 text")?;
            let mut clipboard = arboard::Clipboard::new().context("Open the desktop clipboard")?;
            clipboard
                .set_text(value)
                .context("Write text to the clipboard")?;
        }
    }
    Ok(())
}

#[cfg(not(feature = "desktop"))]
fn clipboard(_: Clipboard) -> Result<()> {
    anyhow::bail!("Clipboard commands require an ExeWiz build with desktop support")
}

#[cfg(feature = "desktop")]
fn message(text: &str, title: &str) -> Result<()> {
    native_desktop_env()?;
    ensure!(
        text.len() <= 4096 && title.len() <= 128,
        "Message or title exceeds the desktop text limit"
    );
    let _ = rfd::MessageDialog::new()
        .set_title(title)
        .set_description(text)
        .set_buttons(rfd::MessageButtons::Ok)
        .show();
    Ok(())
}

#[cfg(not(feature = "desktop"))]
fn message(_: &str, _: &str) -> Result<()> {
    anyhow::bail!("Message boxes require an ExeWiz build with desktop support")
}
