//! A receipt belongs to one exact package at one path. A file's own manifest
//! cannot grant permission to execute or contact an update source.
use crate::{App, Info, Recipe, package, platform};
use anyhow::{Context, Result, ensure};
use semver::Version;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File, TryLockError};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};
use tempfile::NamedTempFile;

// An opt-in network update must not inherit the full local ZIP64 limit.
const MAX_UPDATE: u64 = u32::MAX as u64 - 128 * 1024 * 1024;

#[derive(Default, Deserialize, Serialize)]
struct Receipt {
    digest: String,
    approved: bool,
    updates: bool,
}

/// The launcher never chooses storage based on the contents of a package.
pub fn home() -> Result<PathBuf> {
    let path = match std::env::var_os("EXEWIZ_HOME") {
        Some(p) => PathBuf::from(p),
        None => dirs::data_local_dir()
            .context("No user data folder")?
            .join("ExeWiz"),
    };
    ensure!(path.is_absolute(), "EXEWIZ_HOME must be absolute");
    if !path.exists() {
        let mut builder = fs::DirBuilder::new();
        builder.recursive(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::DirBuilderExt;
            builder.mode(0o700);
        }
        builder.create(&path)?;
    }
    fs::canonicalize(path).context("Cannot access the ExeWiz profile")
}

fn folder(name: &str) -> Result<PathBuf> {
    let path = home()?.join(name);
    fs::create_dir_all(&path)?;
    let meta = fs::symlink_metadata(&path)?;
    ensure!(
        meta.is_dir() && !meta.is_symlink() && path.canonicalize()? == path,
        "An ExeWiz profile directory was redirected"
    );
    Ok(path)
}

fn hash(data: &[u8]) -> String {
    hex::encode(Sha256::digest(data))
}

fn installed_path(id: &str) -> Result<PathBuf> {
    Ok(folder("apps")?.join(format!("{}.ewiz", hash(id.as_bytes()))))
}

fn receipt_path(path: &Path) -> Result<PathBuf> {
    Ok(folder("receipts")?.join(format!(
        "{}.json",
        hash(path.as_os_str().as_encoded_bytes())
    )))
}

fn receipt(path: &Path, digest: &str) -> Result<Receipt> {
    let file = receipt_path(path)?;
    if file.try_exists()? {
        // A damaged receipt revokes consent. It must not lock users out of their library.
        let record: Receipt = serde_json::from_slice(&fs::read(file)?).unwrap_or_default();
        if record.digest == digest {
            return Ok(record);
        }
    }
    Ok(Receipt::default())
}

fn save(path: &Path, info: &Info, approved: bool, updates: bool) -> Result<()> {
    check_opt_in(info, updates)?;
    let record = Receipt {
        digest: info.digest.clone(),
        approved,
        updates,
    };
    wiz_base::save::replace(&receipt_path(path)?, &serde_json::to_vec(&record)?)?;
    Ok(())
}

/// Wait for another ExeWiz to finish, for example when several packages are
/// opened at once.
fn lock() -> Result<File> {
    lock_within(Duration::from_secs(60))
}

fn lock_within(wait: Duration) -> Result<File> {
    let file = File::options()
        .create(true)
        .truncate(false)
        .write(true)
        .read(true)
        .open(home()?.join("manager.lock"))?;
    let end = Instant::now() + wait;
    loop {
        match file.try_lock() {
            Ok(()) => return Ok(file),
            Err(TryLockError::WouldBlock) if Instant::now() < end => {
                std::thread::sleep(Duration::from_millis(50));
            }
            result => {
                result.context("Another ExeWiz operation is in progress. Try again shortly.")?;
            }
        }
    }
}

fn publisher_key() -> Result<[u8; 32]> {
    let path = home()?.join("publisher.ewiz-key");
    if !path.try_exists()? {
        let mut seed = [0u8; 32];
        getrandom::fill(&mut seed)?;
        let mut file = NamedTempFile::new_in(home()?)?;
        file.write_all(&seed)?;
        file.as_file().sync_all()?;
        match file.persist_noclobber(&path) {
            Ok(_) => (),
            Err(e) if e.error.kind() == io::ErrorKind::AlreadyExists => (),
            Err(e) => return Err(e.into()),
        }
    }
    let meta = fs::symlink_metadata(&path)?;
    ensure!(
        meta.is_file() && meta.len() == 32,
        "Invalid publisher key file"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        ensure!(
            meta.permissions().mode() & 0o077 == 0,
            "Publisher key must be private to this account"
        );
    }
    let mut seed = [0; 32];
    File::open(path)?.read_exact(&mut seed)?;
    Ok(seed)
}

/// Signing is automatic for update-capable packages. A generated key never
/// travels with a project or into a published archive.
pub fn build(recipe: &Recipe, output: &Path, sign: bool) -> Result<Info> {
    Ok(build_with_compression(recipe, output, sign, false)?.0)
}

/// Return the verified result and the size of the compatible package for comparison.
pub fn build_with_compression(
    recipe: &Recipe,
    output: &Path,
    sign: bool,
    zipwiz: bool,
) -> Result<(Info, u64)> {
    build_for_platforms(recipe, output, sign, zipwiz, false)
}

/// Build a package with an explicit native platform coverage policy.
pub fn build_for_platforms(
    recipe: &Recipe,
    output: &Path,
    sign: bool,
    zipwiz: bool,
    platform_specific: bool,
) -> Result<(Info, u64)> {
    let profile = home()?;
    for src in &recipe.sources {
        let dir = src
            .root
            .canonicalize()
            .with_context(|| format!("Cannot open {}", src.root.display()))?;
        ensure!(
            !profile.starts_with(&dir),
            "Choose a project folder that does not contain the ExeWiz profile"
        );
    }
    ensure!(
        package::is_package(output),
        "Use a .ewz or .ewiz output filename"
    );
    let seed = (sign || recipe.update.is_some())
        .then(publisher_key)
        .transpose()?;
    if recipe
        .sources
        .iter()
        .any(|source| matches!(source.target.as_str(), "lua" | "wasi"))
    {
        package::check(recipe)?;
        for source in &recipe.sources {
            crate::verify_portable(&source.target, &source.root.join(&source.entry))?;
        }
    }
    package::pack_for_platforms(recipe, output, seed.as_ref(), zipwiz, platform_specific)
}

/// Report final package bytes, including manifest and signature overhead.
pub fn compression_report(original: u64, actual: u64) -> String {
    if actual >= original {
        return format!("ZipWiz kept the standard package ({actual} bytes).");
    }
    let percent = 100.0 * (original - actual) as f64 / original as f64;
    format!(
        "{actual} bytes. ZipWiz saved {} bytes ({percent:.1}%).",
        original - actual
    )
}

pub fn target(info: &Info) -> Result<String> {
    if let Some(target) = info
        .targets
        .iter()
        .find(|t| matches!(t.as_str(), "web" | "lua" | "wasi"))
    {
        return Ok(target.clone());
    }
    let arch = match std::env::consts::ARCH {
        "x86_64" => "x64",
        "aarch64" => "arm64",
        other => other,
    };
    let requested = format!("{}-{arch}", std::env::consts::OS);
    ensure!(
        info.targets.contains(&requested),
        "No native build for {requested}. Available builds: {}",
        info.targets.join(", ")
    );
    Ok(requested)
}

pub fn review(path: &Path) -> Result<App> {
    let path = fs::canonicalize(path).with_context(|| format!("Cannot open {}", path.display()))?;
    ensure!(
        path.is_file() && package::is_package(&path),
        "Choose an .ewz or .ewiz file"
    );
    let info = package::inspect(&path)?;
    let flags = receipt(&path, &info.digest)?;
    let installed = path == installed_path(&info.id)?;
    Ok(App {
        info,
        path,
        updates: flags.updates,
        installed,
        approved: flags.approved,
    })
}

pub fn library_scan() -> Result<(Vec<App>, Vec<String>)> {
    let mut apps = Vec::new();
    let mut issues = Vec::new();
    for file in fs::read_dir(folder("apps")?)? {
        let file = file?;
        if !file.file_type()?.is_file() || !package::is_package(&file.path()) {
            continue;
        }
        match review(&file.path()) {
            Ok(app) if app.installed => apps.push(app),
            Ok(_) => issues.push(format!("Move the unexpected package out of the library: {}", file.path().display())),
            Err(error) => issues.push(format!("Move this damaged file out of the library, then install a new copy. {} ({error:#})",file.path().display())),
        }
    }
    apps.sort_by_key(|a| a.info.name.to_lowercase());
    Ok((apps, issues))
}

pub fn library() -> Result<Vec<App>> {
    let (apps, issues) = library_scan()?;
    for issue in issues {
        eprintln!("{issue}");
    }
    Ok(apps)
}

/// Display only. Unlike App, an inventory entry has no authority to run,
/// remove or update a package and contains no receipt permissions.
#[derive(Serialize)]
pub struct InventoryEntry {
    info: Info,
    path: PathBuf,
    installed: bool,
}

fn inventory_entry(path: &Path) -> Result<InventoryEntry> {
    ensure!(path.canonicalize()? == path, "Redirected package");
    // Receipt data is only a hint. Never trust paths, identities or version
    // numbers from a cache, even when the file size and timestamps match.
    let expected = receipt_path(path)
        .ok()
        .and_then(|receipt| package::open_regular(&receipt).ok())
        .and_then(|file| serde_json::from_reader::<_, Receipt>(file.take(4096)).ok())
        .map(|record| record.digest)
        .filter(|digest| digest.len() == 64 && digest.bytes().all(|b| b.is_ascii_hexdigit()));
    let info = package::inventory(path, expected.as_deref())?;
    ensure!(
        path == installed_path(&info.id)?,
        "Unexpected package at {}",
        path.display()
    );
    Ok(InventoryEntry {
        info,
        path: path.to_owned(),
        installed: true,
    })
}

/// A failed read is not an empty library. Propagate errors to the store
/// instead of showing Install for a package we could not account for.
pub fn inventory() -> Result<Vec<InventoryEntry>> {
    let mut paths = Vec::new();
    for file in fs::read_dir(folder("apps")?)? {
        let file = file?;
        if package::is_package(&file.path()) {
            ensure!(
                file.file_type()?.is_file(),
                "Unexpected package link or directory"
            );
            paths.push(file.path());
        }
    }
    // Bound disk and memory pressure, and share work dynamically so one big
    // package doesn't hold up every small one in its chunk.
    let workers = std::thread::available_parallelism()
        .map_or(1, usize::from)
        .min(3)
        .min(paths.len());
    let pending = std::sync::Mutex::new(paths.iter());
    let mut apps = std::thread::scope(|scope| -> Result<Vec<InventoryEntry>> {
        let mut jobs = Vec::new();
        for _ in 0..workers {
            jobs.push(
                std::thread::Builder::new().spawn_scoped(scope, || -> Result<Vec<_>> {
                    let mut entries = Vec::new();
                    loop {
                        let Some(path) = pending.lock().expect("inventory queue").next() else {
                            return Ok(entries);
                        };
                        entries.push(
                            inventory_entry(path)
                                .with_context(|| format!("Cannot check {}", path.display()))?,
                        );
                    }
                })?,
            );
        }
        let mut entries = Vec::new();
        for job in jobs {
            entries.extend(
                job.join()
                    .map_err(|_| anyhow::anyhow!("Inventory worker failed"))??,
            );
        }
        Ok(entries)
    })?;
    apps.sort_by_cached_key(|app| (app.info.name.to_lowercase(), app.info.id.clone()));
    Ok(apps)
}

/// Register explicitly, then add menu entries for packages installed earlier.
pub fn register_launcher() -> Result<String> {
    let _guard = lock()?;
    platform::register()?;
    let (apps, mut issues) = library_scan()?;
    for app in apps {
        if let Err(e) = platform::shortcut(&app.info.id, &app.info.name, &app.path) {
            issues.push(format!(
                "Could not create a shortcut for {}. {e:#}",
                app.info.name
            ));
        }
    }
    let mut message =
        "Double-click enabled. If prompted, choose ExeWiz as the default app.".to_owned();
    for issue in issues {
        message.push(' ');
        message.push_str(&issue);
    }
    Ok(message)
}

fn unchanged(app: &App) -> Result<()> {
    let path = fs::canonicalize(&app.path)
        .with_context(|| format!("Cannot open {}", app.path.display()))?;
    ensure!(
        path == app.path
            && package::unchanged(&path, &app.info.digest).is_ok_and(|info| info == app.info)
            && app.installed == (path == installed_path(&app.info.id)?),
        "Package changed after review. Open it again."
    );
    let flags = receipt(&path, &app.info.digest)?;
    ensure!(
        flags.approved == app.approved && flags.updates == app.updates,
        "Permissions changed after review. Open it again."
    );
    Ok(())
}

fn check_opt_in(info: &Info, enabled: bool) -> Result<()> {
    ensure!(
        !enabled || (info.update.is_some() && info.signer.is_some()),
        "This package has no signed update source"
    );
    Ok(())
}

pub fn preferences(app: &App, remember: bool, updates: bool) -> Result<()> {
    let _guard = lock()?;
    unchanged(app)?;
    save(&app.path, &app.info, remember, updates)
}

fn same_channel(current: &Info, next: &Info) -> Result<()> {
    ensure!(
        current.id == next.id && current.name == next.name,
        "Different application identity"
    );
    ensure!(
        current.signer.is_some() && next.signer == current.signer,
        "Publisher signing key differs"
    );
    ensure!(
        current.update == next.update && current.mode == next.mode,
        "Update source or package mode changed"
    );
    ensure!(
        current.targets.iter().all(|t| next.targets.contains(t)),
        "Update drops supported platforms or switches between browser and native code"
    );
    target(next)?;
    Ok(())
}

fn newer(current: &Info, next: &Info) -> Result<bool> {
    if next.digest == current.digest {
        return Ok(false);
    }
    same_channel(current, next)?;
    ensure!(
        Version::parse(&next.version)?
            .cmp_precedence(&Version::parse(&current.version)?)
            .is_gt(),
        "Refusing an older or changed same-version build"
    );
    Ok(true)
}

fn copy_bounded(from: impl Read, temp: &mut NamedTempFile, limit: u64) -> Result<()> {
    let size = io::copy(&mut from.take(limit + 1), temp)?;
    ensure!(
        size <= limit,
        "Package exceeds the copy limit of {limit} bytes"
    );
    temp.as_file().sync_all()?;
    Ok(())
}

// The profile lock serializes managed copies. A killed writer cannot run
// NamedTempFile's destructor. Reserve one staging name in the private apps
// directory so the next operation can recover without sweeping other files.
const INCOMING: &str = ".exewiz-managed-copy.part";

fn clear_incoming() -> Result<PathBuf> {
    let dir = folder("apps")?;
    let path = dir.join(INCOMING);
    match path.symlink_metadata() {
        Ok(meta) => {
            ensure!(meta.is_file(), "Unexpected managed staging path");
            fs::remove_file(path).context("Could not clear the interrupted managed copy")?;
        }
        Err(e) if e.kind() == io::ErrorKind::NotFound => (),
        Err(e) => return Err(e.into()),
    }
    Ok(dir)
}

fn managed_copy() -> Result<NamedTempFile> {
    Ok(tempfile::Builder::new()
        .prefix(INCOMING)
        .rand_bytes(0)
        .tempfile_in(clear_incoming()?)?)
}

/// Only copy verified bytes into a managed file. Never adopt another app's
/// identity based on a matching display name or untrusted package ID.
pub fn install(app: &App, updates: bool) -> Result<String> {
    let _guard = lock()?;
    check_opt_in(&app.info, updates)?;
    unchanged(app)?;
    target(&app.info)?;
    let path = installed_path(&app.info.id)?;
    let exists = path.try_exists()?;
    let replace = if exists {
        ensure!(
            fs::symlink_metadata(&path)?.is_file(),
            "Unsafe managed file"
        );
        let prior = review(&path)?;
        ensure!(
            prior.installed,
            "Unexpected application at the install location"
        );
        newer(&prior.info, &app.info).context("This package cannot replace the installed copy. To switch releases manually, remove the existing copy in Library first.")?
    } else {
        true
    };
    if replace {
        let mut temp = managed_copy()?;
        copy_bounded(File::open(&app.path)?, &mut temp, package::MAX_ARCHIVE)?;
        ensure!(
            package::inspect(temp.path())? == app.info,
            "Source changed during installation"
        );
        platform::copy_origin(&app.path, temp.path(), false)?;
        if exists {
            temp.persist(&path)?;
        } else {
            temp.persist_noclobber(&path)?;
        }
    }
    save(&path, &app.info, true, updates)?;
    let notice = match platform::shortcut(&app.info.id, &app.info.name, &path) {
        Ok(()) => "Added to the application menu.".to_owned(),
        Err(e) => format!("Open it from the ExeWiz library. Menu shortcut unavailable: {e:#}"),
    };
    Ok(format!(
        "Installed {} {}. {notice}",
        app.info.name, app.info.version
    ))
}

pub fn remove(app: &App) -> Result<String> {
    let _guard = lock()?;
    ensure!(
        app.installed && app.path == installed_path(&app.info.id)?,
        "Only managed apps can be removed"
    );
    unchanged(app)?;
    clear_incoming()?;
    let platform = target(&app.info).unwrap_or_default();
    let runtime = runtime_path(&app.path, &app.info.digest, &platform)?;
    let clean = runtime.is_dir()
        && package::checked_runtime(&app.path, &app.info.digest, &platform, &runtime).is_ok();
    platform::remove_shortcut(&app.info.id)?;
    let path = receipt_path(&app.path)?;
    if path.try_exists()? {
        fs::remove_file(path)?;
    }
    fs::remove_file(&app.path)?;
    if (clean && fs::remove_dir_all(&runtime).is_err()) || (!clean && runtime.exists()) {
        return Ok(format!(
            "Removed {}. Files in use or changed by the app were left in {}",
            app.info.name,
            runtime.display()
        ));
    }
    Ok(format!(
        "Removed {} from the library. Your original package and personal files were kept.",
        app.info.name
    ))
}

/// How long an update may take. Someone who opens an app waits for it, and
/// someone who asks for the update can wait for a large one.
#[derive(Clone, Copy)]
enum Patience {
    Opening,
    Updating,
}

fn fetch(source: &str, temp: &mut NamedTempFile, patience: Patience) -> Result<bool> {
    if source.starts_with("https://") {
        let config = ureq::Agent::config_builder()
            .https_only(true)
            .max_redirects(4)
            .timeout_connect(Some(Duration::from_secs(8)))
            .timeout_recv_response(Some(Duration::from_secs(30)))
            .timeout_recv_body(Some(match patience {
                Patience::Opening => Duration::from_secs(60),
                Patience::Updating => Duration::from_secs(60 * 60),
            }))
            .build();
        let mut response = ureq::Agent::new_with_config(config)
            .get(source)
            .call()
            .context("Could not retrieve the update over HTTPS")?;
        ensure!(
            response.status() == 200,
            "Update source did not return a file"
        );
        copy_bounded(response.body_mut().as_reader(), temp, MAX_UPDATE).with_context(|| {
            match patience {
                Patience::Opening => "The update did not arrive in time. To wait for it, use Check and update in ExeWiz.",
                Patience::Updating => "The update did not arrive completely",
            }
        })?;
        Ok(true)
    } else {
        let path = Path::new(source);
        ensure!(
            path.is_absolute() && path.is_file() && package::is_package(path),
            "The local update source isn't available on this machine"
        );
        copy_bounded(File::open(path)?, temp, MAX_UPDATE)?;
        Ok(false)
    }
}

/// A download never replaces the only copy until it passes the same package
/// verification as a hand-opened file and the stricter channel checks above.
fn refresh(app: &App, approved: bool, updates: bool, patience: Patience) -> Result<Option<Info>> {
    check_opt_in(&app.info, true)?;
    let source = app.info.update.as_deref().context("No update source")?;
    let mut temp = if app.installed {
        managed_copy()?
    } else {
        NamedTempFile::new_in(app.path.parent().context("Invalid package path")?)
            .context("Cannot write next to the package. Move it to a writable folder.")?
    };
    let remote = fetch(source, &mut temp, patience)?;
    let next = package::inspect(temp.path()).context("Update did not pass verification")?;
    if !newer(&app.info, &next)? {
        return Ok(None);
    }
    platform::copy_origin(&app.path, temp.path(), remote)?;
    if !remote {
        platform::copy_origin(Path::new(source), temp.path(), false)?;
    }
    unchanged(app)?;
    // The new file is as readable as the one it replaces.
    #[cfg(unix)]
    fs::set_permissions(temp.path(), fs::metadata(&app.path)?.permissions())?;
    // Prepare the grant first. The old file cannot acquire the new grant
    // because each record contains the exact package digest.
    save(&app.path, &next, approved, updates)?;
    if let Err(e) = temp.persist(&app.path) {
        save(&app.path, &app.info, app.approved, app.updates)
            .context("Update failed. Re-open the local copy to confirm its permissions.")?;
        return Err(e).context("Could not replace the package");
    }
    Ok(Some(next))
}

pub fn update(app: &App) -> Result<String> {
    let _guard = lock()?;
    unchanged(app)?;
    match refresh(app, app.approved, app.updates, Patience::Updating)? {
        Some(next) => Ok(format!("Updated {} to {}.", next.name, next.version)),
        None => Ok(format!("{} is up to date.", app.info.name)),
    }
}

fn runtime_folder(target: &str) -> Result<PathBuf> {
    #[cfg(target_os = "linux")]
    if target == "web"
        && let Some(path) = platform::browser_folder()
    {
        fs::create_dir_all(&path)?;
        return Ok(fs::canonicalize(path)?);
    }
    #[cfg(not(target_os = "linux"))]
    let _ = target;
    folder("runtime")
}

fn runtime_path(path: &Path, digest: &str, target: &str) -> Result<PathBuf> {
    // An update must not replace a reviewed entry while the OS opens it.
    let mut key = path.as_os_str().as_encoded_bytes().to_vec();
    key.push(0);
    key.extend_from_slice(digest.as_bytes());
    Ok(runtime_folder(target)?.join(hash(&key)))
}

/// Whether a program from this folder runs. Unix lets a folder be moved away
/// from under it, and Windows does not.
fn running(runtime: &Path) -> bool {
    cfg!(unix)
        && runtime.file_name().is_some_and(|name| {
            std::process::Command::new("pgrep")
                .arg("-f")
                .arg(name)
                .stdout(std::process::Stdio::null())
                .status()
                .is_ok_and(|status| status.success())
        })
}

/// Reuse verified, unmodified files at a stable path across launches.
/// Keep changed files out of the verified tree, without discarding app data.
fn stage(path: &Path, info: &Info) -> Result<(crate::Entry, Option<PathBuf>)> {
    let platform = target(info)?;
    let runtime = runtime_path(path, &info.digest, &platform)?;
    if let Ok(entry) = package::checked_runtime(path, &info.digest, &platform, &runtime) {
        platform::propagate_origin(path, &entry, false)?;
        return Ok((entry, None));
    }
    let stage = tempfile::tempdir_in(runtime_folder(&platform)?)?;
    let tree = stage.path().join("app");
    let mut entry = package::extract(path, &info.digest, &platform, &tree)?;
    platform::propagate_origin(path, &entry, false)?;
    entry.path = runtime.join(entry.path.strip_prefix(&tree)?);
    let mut preserved = None;
    if runtime.try_exists()? {
        ensure!(
            platform == "web" || !running(&runtime),
            "Close the previous app and try again. Files in use were not replaced."
        );
        let archive = tempfile::Builder::new()
            .prefix("previous-")
            .tempdir_in(folder("saved")?)?;
        let old = archive.path().join("app");
        fs::rename(&runtime, &old)
            .context("Close the previous app and try again. Files in use were not replaced.")?;
        let _ = archive.keep();
        preserved = Some(old);
    }
    if let Err(error) = fs::rename(tree, &runtime) {
        if let Some(old) = preserved {
            fs::rename(old, &runtime)?;
        }
        return Err(error).context("Could not prepare the application folder");
    }
    Ok((entry, preserved))
}

pub fn play(app: &App, remember: bool, updates: bool) -> Result<String> {
    launch_version(app, Some((remember, updates)))
}

/// Run the exact version the tester approved without fetching updates or
/// changing the launch and update preferences of this copy.
pub fn play_tested(app: &App) -> Result<String> {
    launch_version(app, None)
}

fn launch_version(app: &App, preferences: Option<(bool, bool)>) -> Result<String> {
    let (info, note, output) = launch_parts(app, preferences)?;
    Ok(format!(
        "Opened {} {}.{note}{output}",
        info.name, info.version
    ))
}

/// Launch and return the version that ran, any note for the person and the
/// output of a portable program, unformatted.
pub(crate) fn launch_parts(
    app: &App,
    preferences: Option<(bool, bool)>,
) -> Result<(Info, String, String)> {
    let guard = lock()?;
    unchanged(app)?;
    let (remember, updates) = preferences.unwrap_or_default();
    check_opt_in(&app.info, updates)?;
    let mut info = app.info.clone();
    let mut note = String::new();
    if updates {
        match refresh(app, remember, updates, Patience::Opening) {
            Ok(Some(next)) => info = next,
            Ok(None) => (),
            Err(e) => note = format!(" Update unavailable. Kept the verified local copy. {e:#}"),
        }
    }
    let (entry, preserved) = stage(&app.path, &info)?;
    if let Some(old) = preserved {
        note.push_str(&format!(" Previous files kept at {}", old.display()));
    }
    if preferences.is_some() {
        save(&app.path, &info, remember, updates)?;
    }
    drop(guard);
    let output = crate::runtime::launch(&info, &entry)?;
    Ok((info, note, output))
}

/// Run the exact reviewed native version, without fetching an update or
/// changing its receipt. Keep the caller's working directory and standard I/O.
pub fn run_terminal(app: &App, args: &[std::ffi::OsString]) -> Result<std::process::ExitStatus> {
    let guard = lock()?;
    unchanged(app)?;
    launch_terminal(app, args, guard)
}

/// The caller has explicitly approved this path for one run. Inspect the
/// complete archive under the manager lock, then stage those exact bytes.
/// No earlier App or permission decision can be supplied by the caller.
pub fn run_terminal_once(
    path: &Path,
    args: &[std::ffi::OsString],
) -> Result<std::process::ExitStatus> {
    let guard = lock()?;
    let app = review(path)?;
    launch_terminal(&app, args, guard)
}

fn launch_terminal(
    app: &App,
    args: &[std::ffi::OsString],
    guard: File,
) -> Result<std::process::ExitStatus> {
    ensure!(
        !package::is_portable_target(&target(&app.info)?),
        "Use ewiz run for browser, Lua or WASI packages"
    );
    let (entry, preserved) = stage(&app.path, &app.info)?;
    if let Some(old) = preserved {
        eprintln!("Previous files kept at {}", old.display());
    }
    // A package can ship a separate CLI alongside its desktop entry. The
    // entire tree, including this companion, was just checked against the archive.
    let companion = entry.path.with_file_name(if cfg!(windows) {
        "ewz-cli.exe"
    } else {
        "ewz-cli"
    });
    let binary = if companion.try_exists()? {
        platform::copy_origin(&app.path, &companion, false)?;
        &companion
    } else {
        &entry.path
    };
    ensure!(
        binary.symlink_metadata()?.is_file(),
        "No terminal executable. Include ewz-cli next to the desktop app"
    );
    let env = crate::sdk::environment(&app.info, &entry)?;
    drop(guard);
    std::process::Command::new(binary)
        .envs(env)
        .args(args)
        .status()
        .context("Could not run the packaged command in this terminal")
}
