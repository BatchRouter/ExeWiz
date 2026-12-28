use anyhow::{Context, Result, bail, ensure};
use std::io::Cursor;

use super::portable_path;

const MACH_X64: u32 = 0x0100_0007;
const MACH_ARM64: u32 = 0x0100_000c;

// The caller supplies bounded reads from the same directory or archive being checked.
pub(super) fn check_entry(
    target: &str,
    entry: &str,
    size: impl Fn(&str) -> Option<u64>,
    mut read: impl FnMut(&str, u64, usize) -> Result<Vec<u8>>,
) -> Result<String> {
    let binary = if target.starts_with("macos-") {
        ensure!(
            entry.ends_with(".app"),
            "Select a .app bundle for this macOS target"
        );
        let path = format!("{entry}/Contents/Info.plist");
        let length = size(&path).context("The .app bundle has no Contents/Info.plist")?;
        ensure!(length <= 256 * 1024, ".app Info.plist exceeds 256 KiB");
        let plist = read(&path, 0, length as usize)?;
        // Deserialize just the required String. Unknown properties need not be materialized.
        #[derive(serde::Deserialize)]
        struct Bundle {
            #[serde(rename = "CFBundleExecutable")]
            executable: String,
        }
        let bundle: Bundle = plist::from_reader(Cursor::new(plist))
            .context("Need a valid .app Info.plist with CFBundleExecutable")?;
        portable_path(&bundle.executable)?;
        ensure!(
            !bundle.executable.contains('/'),
            "CFBundleExecutable must be a filename"
        );
        format!("{entry}/Contents/MacOS/{}", bundle.executable)
    } else {
        entry.to_owned()
    };
    let length = size(&binary).with_context(|| format!("Entry point {binary} is missing"))?;
    let mut read = |offset: u64, len: usize| {
        ensure!(
            offset
                .checked_add(len as u64)
                .is_some_and(|end| end <= length),
            "Entry point {binary} has a truncated executable header"
        );
        read(&binary, offset, len)
    };
    match target {
        "web" => {
            ensure!(
                entry.to_ascii_lowercase().ends_with(".html"),
                "Web entry point must be an .html file"
            );
            ensure!(length > 0, "Web entry point is empty");
            let prefix = read(0, length.min(65536) as usize)?;
            ensure!(
                !prefix.contains(&0) && prefix.contains(&b'<') && prefix.contains(&b'>'),
                "Choose a text HTML page with markup, such as index.html. A renamed native program cannot run in the browser."
            );
        }
        "wasi" => {
            ensure!(
                entry.to_ascii_lowercase().ends_with(".wasm") && (8..=32 << 20).contains(&length),
                "WASI entry must be a .wasm module no larger than 32 MiB"
            );
            ensure!(
                read(0, 8)? == b"\0asm\x01\0\0\0",
                "WASI entry needs a core WebAssembly version 1 header"
            );
        }
        "lua" => {
            ensure!(
                entry.to_ascii_lowercase().ends_with(".lua") && (1..=8 << 20).contains(&length),
                "Lua entry must be a nonempty .lua file no larger than 8 MiB"
            );
            let bytes = read(0, length as usize)?;
            ensure!(
                !bytes.contains(&0) && std::str::from_utf8(&bytes).is_ok(),
                "Lua entry must be UTF-8 text without NUL bytes"
            );
        }
        _ => check_executable(target, entry, length, read)?,
    }
    Ok(binary)
}

/// Also used to check the output of a lab compiler before running it.
pub(super) fn check_executable(
    target: &str,
    entry: &str,
    length: u64,
    read: impl FnMut(u64, usize) -> Result<Vec<u8>>,
) -> Result<()> {
    match target {
        "windows-x64" => check_pe(entry, 0x8664, read)?,
        "windows-arm64" => check_pe(entry, 0xaa64, read)?,
        "linux-x64" => check_elf(62, length, read)?,
        "linux-arm64" => check_elf(183, length, read)?,
        "macos-x64" => check_mach(MACH_X64, length, read)?,
        "macos-arm64" => check_mach(MACH_ARM64, length, read)?,
        _ => bail!("Unknown target {target}"),
    }
    Ok(())
}

fn check_pe(
    entry: &str,
    machine: u16,
    mut read: impl FnMut(u64, usize) -> Result<Vec<u8>>,
) -> Result<()> {
    ensure!(
        entry.to_ascii_lowercase().ends_with(".exe"),
        "Windows entry point must be an .exe file"
    );
    let dos = read(0, 64)?;
    ensure!(&dos[..2] == b"MZ", "Windows entry point lacks a PE header");
    let offset = u64::from(le32(&dos[60..64]));
    ensure!(
        (64..=1024 * 1024).contains(&offset),
        "PE header offset is out of range"
    );
    let header = read(offset, 94)?;
    ensure!(
        &header[..4] == b"PE\0\0",
        "Windows entry point lacks a PE header"
    );
    ensure!(
        le16(&header[4..6]) == machine,
        "PE architecture does not match the selected target"
    );
    let characteristics = le16(&header[22..24]);
    let subsystem = le16(&header[92..94]);
    ensure!(
        le16(&header[6..8]) > 0
            && le16(&header[20..22]) >= 112
            && characteristics & 0x0002 != 0
            && characteristics & 0x2000 == 0
            && le16(&header[24..26]) == 0x020b
            && le32(&header[40..44]) > 0
            && matches!(subsystem, 2 | 3),
        "PE entry point must be a 64-bit Windows GUI or console executable"
    );
    Ok(())
}

fn check_elf(
    machine: u16,
    length: u64,
    mut read: impl FnMut(u64, usize) -> Result<Vec<u8>>,
) -> Result<()> {
    let header = read(0, 64)?;
    ensure!(
        &header[..7] == b"\x7fELF\x02\x01\x01",
        "Linux entry point must be a 64-bit little-endian ELF"
    );
    ensure!(
        le16(&header[18..20]) == machine,
        "ELF architecture does not match the selected target"
    );
    let ph_offset = le64(&header[32..40]);
    let ph_size = u64::from(le16(&header[54..56]));
    let ph_count = u64::from(le16(&header[56..58]));
    ensure!(
        matches!(le16(&header[16..18]), 2 | 3)
            && le64(&header[24..32]) > 0
            && ph_offset >= 64
            && ph_size == 56
            && ph_count > 0
            && ph_offset
                .checked_add(ph_size * ph_count)
                .is_some_and(|end| end <= length),
        "ELF entry point must be a linked Linux executable with program headers"
    );
    Ok(())
}

fn check_mach(
    cpu: u32,
    length: u64,
    mut read: impl FnMut(u64, usize) -> Result<Vec<u8>>,
) -> Result<()> {
    let magic = read(0, 8)?;
    let (slice, slice_len) = match &magic[..4] {
        b"\xca\xfe\xba\xbe" | b"\xca\xfe\xba\xbf" => {
            let count = be32(&magic[4..8]) as usize;
            ensure!(
                (1..=16).contains(&count),
                "Universal Mach-O has an unsupported slice count"
            );
            let entry_len = if magic[3] == 0xbf { 32 } else { 20 };
            let table = read(8, entry_len * count)?;
            let mut found = None;
            for entry in table
                .chunks_exact(entry_len)
                .filter(|entry| be32(&entry[..4]) == cpu)
            {
                let (offset, size) = if entry_len == 32 {
                    (be64(&entry[8..16]), be64(&entry[16..24]))
                } else {
                    (
                        u64::from(be32(&entry[8..12])),
                        u64::from(be32(&entry[12..16])),
                    )
                };
                ensure!(
                    offset >= (8 + entry_len * count) as u64
                        && size >= 32
                        && offset.checked_add(size).is_some_and(|end| end <= length),
                    "Universal Mach-O slice is outside the executable"
                );
                ensure!(
                    found.replace((offset, size)).is_none(),
                    "Repeated architecture in universal Mach-O"
                );
            }
            found.context("Universal Mach-O has no slice for the selected target")?
        }
        _ => (0, length),
    };
    let header = read(slice, 32)?;
    ensure!(
        &header[..4] == b"\xcf\xfa\xed\xfe",
        "macOS entry point must be a 64-bit Mach-O"
    );
    ensure!(
        le32(&header[4..8]) == cpu,
        "Mach-O architecture does not match the selected target"
    );
    let count = le32(&header[16..20]);
    let command_bytes = le32(&header[20..24]);
    ensure!(
        le32(&header[12..16]) == 2
            && count > 0
            && u64::from(count) * 8 <= u64::from(command_bytes)
            && u64::from(command_bytes) + 32 <= slice_len,
        "Mach-O entry point must be an executable with complete load commands"
    );
    Ok(())
}

pub(super) fn maybe_executable(first_bytes: &[u8]) -> bool {
    [
        b"\x7fELF",
        b"\xcf\xfa\xed\xfe",
        b"\xca\xfe\xba\xbe",
        b"\xca\xfe\xba\xbf",
    ]
    .iter()
    .any(|magic| first_bytes.starts_with(*magic))
}

fn le16(bytes: &[u8]) -> u16 {
    u16::from_le_bytes(bytes.try_into().expect("two-byte field"))
}
fn le32(bytes: &[u8]) -> u32 {
    u32::from_le_bytes(bytes.try_into().expect("four-byte field"))
}
fn le64(bytes: &[u8]) -> u64 {
    u64::from_le_bytes(bytes.try_into().expect("eight-byte field"))
}
fn be32(bytes: &[u8]) -> u32 {
    u32::from_be_bytes(bytes.try_into().expect("four-byte field"))
}
fn be64(bytes: &[u8]) -> u64 {
    u64::from_be_bytes(bytes.try_into().expect("eight-byte field"))
}
