use std::{
    ffi::{OsStr, OsString},
    fs::{self, File},
    io::{self, Read},
    os::windows::ffi::{OsStrExt, OsStringExt},
    path::{Path, PathBuf},
    ptr::null,
};

use ::windows::{
    Win32::{
        System::Com::{
            CLSCTX_INPROC_SERVER, COINIT_APARTMENTTHREADED, CoCreateInstance, CoInitializeEx,
            CoTaskMemFree, CoUninitialize, IPersistFile,
        },
        UI::Shell::{
            FOLDERID_Programs, IShellLinkW, KF_FLAG_DEFAULT, SHGetKnownFolderPath, ShellLink,
        },
    },
    core::{Interface, PCWSTR},
};
use anyhow::{Context, Result, ensure};
use windows_sys::Win32::{
    Storage::FileSystem::GetDiskFreeSpaceExW,
    UI::{
        Shell::{SHCNE_ASSOCCHANGED, SHCNF_IDLIST, SHChangeNotify, ShellExecuteW},
        WindowsAndMessaging::SW_SHOWNORMAL,
    },
};
use winreg::{
    RegKey,
    enums::{HKEY_CLASSES_ROOT, HKEY_CURRENT_USER, KEY_READ, KEY_WRITE},
};

use super::{ignore_missing, install_launcher, launcher_path, menu::Menu};
use crate::Entry;
use crate::package::PACKAGE_EXTENSIONS;

const CLASSES: &str = r"Software\Classes";
const PROG_ID: &str = "BatchRouter.ExeWiz.Package";
const CAPABILITIES: &str = r"Software\BatchRouter\ExeWiz\Capabilities";
const REGISTERED_APPS: &str = r"Software\RegisteredApplications";

pub(super) fn launch(entry: &Entry, _env: &super::Environment) -> Result<()> {
    if entry.target != "web" {
        ensure!(
            entry
                .path
                .extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("exe")),
            "The Windows native entry must be an .exe file"
        );
    }
    let file = wide(&shell_path(&entry.path));
    let parent = wide(&shell_path(
        entry
            .path
            .parent()
            .context("The program folder is missing")?,
    ));
    // Use the ordinary Shell open action and its policy checks. No special masks are set.
    let result = unsafe {
        ShellExecuteW(
            std::ptr::null_mut(),
            null(),
            file.as_ptr(),
            null(),
            parent.as_ptr(),
            SW_SHOWNORMAL,
        )
    } as isize;
    ensure!(
        result > 32,
        "Windows could not open this app (Shell code {result})"
    );
    Ok(())
}

pub(super) fn register() -> Result<()> {
    require_real_profile()?;
    let path = if let Some(installed) = installed_launcher()? {
        // A personal copy would keep this version after an upgrade.
        let _ = fs::remove_file(launcher_path()?);
        installed
    } else {
        install_launcher()?
    };
    let hive = RegKey::predef(HKEY_CURRENT_USER);
    let (classes, _) = hive.create_subkey(CLASSES)?;
    let (prog, _) = classes.create_subkey(PROG_ID)?;
    prog.set_value("", &"ExeWiz package")?;
    let (open, _) = prog.create_subkey(r"shell\open\command")?;
    let mut command = quoted(&shell_path(&path))?;
    command.push(" \"%1\"");
    open.set_value("", &command)?;

    let (capabilities, _) = hive.create_subkey(CAPABILITIES)?;
    capabilities.set_value("ApplicationName", &"ExeWiz")?;
    capabilities.set_value("ApplicationDescription", &"Run .ewz and .ewiz apps")?;
    let (associations, _) = capabilities.create_subkey("FileAssociations")?;
    for extension in PACKAGE_EXTENSIONS {
        let suffix = format!(".{extension}");
        let (key, _) = classes.create_subkey(&suffix)?;
        key.create_subkey("OpenWithProgids")?
            .0
            .set_value(PROG_ID, &"")?;
        let merged = RegKey::predef(HKEY_CLASSES_ROOT).open_subkey(&suffix);
        let previous = optional(merged.and_then(|key| key.get_value::<String, _>("")))?;
        if previous.as_deref().is_none_or(str::is_empty) {
            key.set_value("", &PROG_ID)?;
        }
        associations.set_value(&suffix, &PROG_ID)?;
    }
    hive.create_subkey(REGISTERED_APPS)?
        .0
        .set_value("ExeWiz", &CAPABILITIES)?;
    refresh();
    Ok(())
}

pub(super) fn unregister() -> Result<()> {
    require_real_profile()?;
    let hive = RegKey::predef(HKEY_CURRENT_USER);
    if let Some(classes) = optional(hive.open_subkey_with_flags(CLASSES, KEY_WRITE | KEY_READ))? {
        for extension in PACKAGE_EXTENSIONS {
            let suffix = format!(".{extension}");
            if let Some(key) =
                optional(classes.open_subkey_with_flags(&suffix, KEY_WRITE | KEY_READ))?
            {
                if optional(key.get_value::<String, _>(""))?.as_deref() == Some(PROG_ID) {
                    ignore_missing(key.delete_value(""))?;
                }
                if let Some(openwith) =
                    optional(key.open_subkey_with_flags("OpenWithProgids", KEY_WRITE | KEY_READ))?
                {
                    ignore_missing(openwith.delete_value(PROG_ID))?;
                }
            }
        }
        ignore_missing(classes.delete_subkey_all(PROG_ID))?;
    }
    if let Some(apps) =
        optional(hive.open_subkey_with_flags(REGISTERED_APPS, KEY_WRITE | KEY_READ))?
        && optional(apps.get_value::<String, _>("ExeWiz"))?.as_deref() == Some(CAPABILITIES)
    {
        ignore_missing(apps.delete_value("ExeWiz"))?;
    }
    ignore_missing(hive.delete_subkey_all(CAPABILITIES))?;
    refresh();
    Ok(())
}

fn optional<T>(result: io::Result<T>) -> Result<Option<T>> {
    match result {
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(None),
        result => Ok(Some(result?)),
    }
}

fn refresh() {
    // The association change carries no item references.
    unsafe { SHChangeNotify(SHCNE_ASSOCCHANGED as i32, SHCNF_IDLIST, null(), null()) }
}

// Inno Setup installs both executables in the chosen directory. Only use
// a sibling launcher when this process itself is running from that install.
fn installed_launcher() -> Result<Option<PathBuf>> {
    let Some(key) = optional(RegKey::predef(HKEY_CURRENT_USER).open_subkey(
        r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{6E0C7A52-3B1F-4C59-9E3A-5D2B8E7F0A11}_is1",
    ))? else {
        return Ok(None);
    };
    let installed: String = key.get_value("InstallLocation")?;
    let Some(folder) = optional(Path::new(&installed).canonicalize())? else {
        return Ok(None);
    };
    let current = std::env::current_exe()?.canonicalize()?;
    Ok((current.parent() == Some(folder.as_path())).then(|| folder.join("ExeWiz.exe")))
}

fn menu_launcher() -> Result<PathBuf> {
    match installed_launcher()? {
        Some(installed) => Ok(installed),
        None => launcher_path(),
    }
}

pub(super) fn free_space(folder: &Path) -> Result<u64> {
    let folder = wide(folder.as_os_str());
    let mut free = 0;
    let known = unsafe {
        GetDiskFreeSpaceExW(
            folder.as_ptr(),
            &mut free,
            std::ptr::null_mut(),
            std::ptr::null_mut(),
        )
    };
    ensure!(known != 0, io::Error::last_os_error());
    Ok(free)
}

pub(super) fn shortcut(id: &str, name: &str, package: &Path) -> Result<()> {
    require_real_profile()?;
    let launcher = menu_launcher()?;
    ensure!(
        launcher.is_file(),
        "Enable ExeWiz file integration before creating menu shortcuts"
    );
    let menu = menu()?;
    fs::create_dir_all(&menu.folder)?;
    let shortcut = menu.choose(id, name)?;
    let staging = tempfile::tempdir_in(&menu.folder)?;
    let new_link = staging.path().join("app.lnk");
    create_link(&new_link, &launcher, name, package)?;
    fs::rename(new_link, &shortcut).context("Could not save the ExeWiz Start menu shortcut")?;
    menu.keep(id, &shortcut)
}

pub(super) fn remove_shortcut(id: &str) -> Result<()> {
    if std::env::var_os("EXEWIZ_HOME").is_some() {
        return Ok(());
    }
    menu()?.remove(id)
}

fn require_real_profile() -> Result<()> {
    ensure!(
        std::env::var_os("EXEWIZ_HOME").is_none(),
        "Windows desktop integration is unavailable with an isolated ExeWiz profile"
    );
    Ok(())
}

fn menu() -> Result<Menu> {
    // SHGetKnownFolderPath honors managed and redirected Start menu locations.
    let raw = unsafe { SHGetKnownFolderPath(&FOLDERID_Programs, KF_FLAG_DEFAULT, None)? };
    // The shell allocates a NUL-terminated buffer. Read it before handing it back to COM.
    let folder = unsafe { OsString::from_wide(raw.as_wide()) };
    unsafe { CoTaskMemFree(Some(raw.0.cast())) };
    Ok(Menu {
        folder: PathBuf::from(folder).join("ExeWiz"),
        names: crate::home()?.join("menu"),
        extension: "lnk",
        id_prefix: "app-",
    })
}

fn create_link(path: &Path, launcher: &Path, name: &str, package: &Path) -> Result<()> {
    let launcher = wide(&shell_path(launcher));
    let args = wide(&quoted(&shell_path(package))?);
    let name = wide(OsStr::new(name));
    let path = wide(&shell_path(path));
    struct Uninitialize;
    impl Drop for Uninitialize {
        fn drop(&mut self) {
            unsafe { CoUninitialize() }
        }
    }
    // Register the apartment before creating shell COM objects. The guard outlives them.
    unsafe {
        CoInitializeEx(None, COINIT_APARTMENTTHREADED).ok()?;
        let _apartment = Uninitialize;
        let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
        link.SetPath(PCWSTR(launcher.as_ptr()))?;
        link.SetArguments(PCWSTR(args.as_ptr()))?;
        link.SetDescription(PCWSTR(name.as_ptr()))?;
        let persist: IPersistFile = link.cast()?;
        persist.Save(PCWSTR(path.as_ptr()), true)?;
    }
    Ok(())
}

fn wide(text: &OsStr) -> Vec<u16> {
    text.encode_wide().chain([0]).collect()
}

fn shell_path(path: &Path) -> OsString {
    let wide: Vec<u16> = path.as_os_str().encode_wide().collect();
    let prefix = |ascii: &str| ascii.encode_utf16().collect::<Vec<_>>();
    if let Some(rest) = wide.strip_prefix(prefix(r"\\?\UNC\").as_slice()) {
        OsString::from_wide(
            &prefix(r"\\")
                .into_iter()
                .chain(rest.iter().copied())
                .collect::<Vec<_>>(),
        )
    } else if let Some(rest) = wide.strip_prefix(prefix(r"\\?\").as_slice()) {
        OsString::from_wide(rest)
    } else {
        path.as_os_str().to_os_string()
    }
}

fn quoted(path: &OsStr) -> Result<OsString> {
    ensure!(
        !path
            .encode_wide()
            .any(|unit| unit == 0 || unit == u16::from(b'"')),
        "The shortcut path is invalid"
    );
    let mut quoted = OsString::from("\"");
    quoted.push(path);
    quoted.push("\"");
    Ok(quoted)
}

fn origin_stream(path: &Path) -> PathBuf {
    let mut stream = path.as_os_str().to_owned();
    stream.push(":Zone.Identifier");
    PathBuf::from(stream)
}

fn read_origin(from: &Path) -> Result<Vec<u8>> {
    const LIMIT: u64 = 32 * 1024;
    let mut origin = Vec::new();
    if let Some(file) = optional(File::open(origin_stream(from)))? {
        file.take(LIMIT + 1).read_to_end(&mut origin)?;
        ensure!(
            origin.len() as u64 <= LIMIT,
            "The file's Windows security zone metadata is too large"
        );
    }
    Ok(origin)
}

pub(super) fn copy_origin(from: &Path, to: &Path, downloaded: bool) -> Result<()> {
    let mut origin = read_origin(from)?;
    if downloaded && zone(&origin) < 3 {
        // A download must keep at least the Internet security zone.
        origin = b"[ZoneTransfer]\r\nZoneId=3\r\n".to_vec();
    }
    if !origin.is_empty() && zone(&read_origin(to)?) <= zone(&origin) {
        fs::write(origin_stream(to), origin).context(
            "Could not retain the Windows download security zone. Use an NTFS app storage location",
        )?;
    }
    Ok(())
}

fn zone(origin: &[u8]) -> u8 {
    String::from_utf8_lossy(origin)
        .lines()
        .filter_map(|line| line.trim().split_once('='))
        .filter(|(key, _)| key.trim().eq_ignore_ascii_case("ZoneId"))
        .filter_map(|(_, value)| value.trim().parse::<u8>().ok())
        .filter(|zone| *zone <= 4)
        .max()
        .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shell_paths_convert_local_and_network_paths() {
        assert_eq!(
            shell_path(Path::new(r"\\?\C:\Apps\ExeWiz.exe")),
            r"C:\Apps\ExeWiz.exe"
        );
        assert_eq!(
            shell_path(Path::new(r"\\?\UNC\server\Apps\Game.ewiz")),
            r"\\server\Apps\Game.ewiz"
        );
    }

    #[test]
    fn shortcut_quoting_preserves_the_full_argument() {
        let path = OsStr::new(r"C:\My Games\Hello & Play.ewiz");
        assert_eq!(quoted(path).unwrap(), "\"C:\\My Games\\Hello & Play.ewiz\"");
        assert!(quoted(OsStr::new("bad\"path")).is_err());
    }

    #[test]
    fn preserve_download_origin_when_copying_packages() {
        let temporary = tempfile::tempdir().unwrap();
        let from = temporary.path().join("download.ewiz");
        let to = temporary.path().join("managed.ewiz");
        fs::write(&from, "fixture").unwrap();
        fs::write(&to, "fixture").unwrap();
        let zone = "[ZoneTransfer]\r\nZoneId=3\r\nHostUrl=https://example.com/download.ewiz\r\n";
        fs::write(origin_stream(&from), zone).unwrap();
        copy_origin(&from, &to, false).unwrap();
        assert_eq!(fs::read_to_string(origin_stream(&to)).unwrap(), zone);
        copy_origin(&from, &to, true).unwrap();
        assert_eq!(fs::read_to_string(origin_stream(&to)).unwrap(), zone);
        fs::write(origin_stream(&from), "[ZoneTransfer]\r\nZoneId=1\r\n").unwrap();
        copy_origin(&from, &to, false).unwrap();
        assert_eq!(fs::read_to_string(origin_stream(&to)).unwrap(), zone);
        fs::remove_file(origin_stream(&from)).unwrap();
        copy_origin(&from, &to, true).unwrap();
        assert_eq!(
            fs::read_to_string(origin_stream(&to)).unwrap(),
            "[ZoneTransfer]\r\nZoneId=3\r\n"
        );
    }

    #[test]
    fn create_a_real_shell_link_without_touching_the_start_menu() {
        let temporary = tempfile::tempdir().unwrap();
        let package = temporary.path().join("Example game.ewiz");
        fs::write(&package, "fixture").unwrap();
        let shortcut = temporary.path().join("game.lnk");
        create_link(
            &shortcut,
            &std::env::current_exe().unwrap(),
            "Test app",
            &package,
        )
        .unwrap();
        let bytes = fs::read(shortcut).unwrap();
        // Shell Link HeaderSize and LinkCLSID from the Windows Shell Link Binary File Format.
        assert_eq!(&bytes[..8], b"L\0\0\0\x01\x14\x02\0");
    }
}
