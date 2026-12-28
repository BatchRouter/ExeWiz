use std::ffi::OsString;
use std::io;
use std::path::PathBuf;

pub fn available() -> bool {
    std::env::var_os("EXEWIZ_SDK_VERSION").is_some_and(|version| version == "1")
}

pub fn get(name: &str) -> io::Result<OsString> {
    if !available() {
        return Err(io::Error::other("ExeWiz SDK v1 is unavailable"));
    }
    std::env::var_os(name).ok_or_else(|| io::Error::other(format!("Missing {name}")))
}

pub fn save_path(slot: &str) -> io::Result<PathBuf> {
    let alphanumeric = |byte: u8| byte.is_ascii_lowercase() || byte.is_ascii_digit();
    if slot.len() > 64
        || !slot.bytes().next().is_some_and(alphanumeric)
        || !slot
            .bytes()
            .all(|byte| alphanumeric(byte) || byte == b'-' || byte == b'_')
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "Invalid ExeWiz save slot",
        ));
    }
    Ok(PathBuf::from(get("EXEWIZ_SAVE_DIR")?).join(format!("slot-{slot}.txt")))
}
