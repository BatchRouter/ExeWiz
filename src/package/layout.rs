use super::*;

pub(super) const LEGACY_MAX_CENTRAL: u64 = 16 << 20;
const MAX_CENTRAL: u64 = 96 << 20;

#[derive(Debug)]
pub(super) struct Layout {
    pub central: u64,
    pub length: u64,
    pub count: usize,
    pub zip64: bool,
}

// Check central-directory and allocation bounds before ZipArchive::new and
// filter ZIP methods before the broader ZipWiz dependencies can invoke them.
pub(super) fn preflight(reader: &mut (impl Read + Seek), size: u64) -> Result<Layout> {
    ensure!(size >= 22, "Package is not a ZIP");
    ensure!(
        &read_at::<4>(reader, 0)? == b"PK\x03\x04",
        "Package must begin with a ZIP local header"
    );
    let end_offset = size - 22;
    let end = read_at::<22>(reader, end_offset)?;
    ensure!(
        &end[..4] == b"PK\x05\x06" && end[4..8] == [0; 4] && end[20..] == [0; 2],
        "Invalid ExeWiz ZIP trailer"
    );
    let disk_entries = u64::from(le16(&end[8..10]));
    let entries = u64::from(le16(&end[10..12]));
    let length32 = u64::from(le32(&end[12..16]));
    let central32 = u64::from(le32(&end[16..20]));
    ensure!(
        disk_entries == entries,
        "Split ExeWiz archives are unsupported"
    );

    let possible_locator = end_offset.checked_sub(20);
    let mut zip64 = false;
    let mut central_end = end_offset;
    let mut count = entries;
    let mut length = length32;
    let mut central = central32;
    if let Some(locator_offset) = possible_locator {
        let locator = read_at::<20>(reader, locator_offset)?;
        if &locator[..4] == b"PK\x06\x07" {
            let trailer_offset = le64(&locator[8..16]);
            ensure!(
                locator[4..8] == [0; 4]
                    && le32(&locator[16..20]) == 1
                    && trailer_offset.checked_add(56) == Some(locator_offset),
                "Invalid ExeWiz ZIP64 locator"
            );
            let trailer = read_at::<56>(reader, trailer_offset)?;
            ensure!(
                &trailer[..4] == b"PK\x06\x06"
                    && le64(&trailer[4..12]) == 44
                    && trailer[16..24] == [0; 8]
                    && le64(&trailer[24..32]) == le64(&trailer[32..40]),
                "Invalid ExeWiz ZIP64 trailer"
            );
            count = le64(&trailer[32..40]);
            length = le64(&trailer[40..48]);
            central = le64(&trailer[48..56]);
            ensure!(
                fits_legacy(entries, count, u64::from(u16::MAX))
                    && fits_legacy(length32, length, u64::from(u32::MAX))
                    && fits_legacy(central32, central, u64::from(u32::MAX)),
                "Inconsistent ExeWiz ZIP and ZIP64 trailers"
            );
            zip64 = true;
            central_end = trailer_offset;
        }
    }

    ensure!(
        (1..=MAX_FILES as u64 + 2).contains(&count)
            && length <= MAX_CENTRAL
            && count * 46 <= length
            && central.checked_add(length) == Some(central_end),
        "Invalid ExeWiz ZIP central directory bounds"
    );
    let mut position = central;
    for _ in 0..count {
        ensure!(
            position + 46 <= central_end,
            "Truncated ZIP central directory"
        );
        let header = read_at::<46>(reader, position)?;
        let flags = le16(&header[8..10]);
        let method = le16(&header[10..12]);
        let name_len = le16(&header[28..30]);
        let extra_len = le16(&header[30..32]);
        ensure!(
            &header[..4] == b"PK\x01\x02"
                && (1..=300).contains(&name_len)
                && extra_len <= 512
                && header[32..36] == [0; 4]
                && flags & 0x2041 == 0
                && matches!(method, 0 | 8),
            "Unsupported ZIP central directory entry"
        );
        let extra_start = position + 46 + u64::from(name_len);
        position = extra_start + u64::from(extra_len);
        ensure!(
            position <= central_end,
            "Truncated ZIP central directory entry"
        );
        if extra_len != 0 && !zip64 {
            let mut fields = [0; 512];
            reader.seek(SeekFrom::Start(extra_start))?;
            reader.read_exact(&mut fields[..extra_len as usize])?;
            let mut fields = &fields[..extra_len as usize];
            while !fields.is_empty() {
                ensure!(fields.len() >= 4, "Truncated ZIP extra field");
                let tag = le16(&fields[..2]);
                let length = usize::from(le16(&fields[2..4]));
                fields = fields
                    .get(4 + length..)
                    .context("Truncated ZIP extra field")?;
                zip64 |= tag == 1;
            }
        }
    }
    ensure!(
        position == central_end,
        "ZIP central directory length does not match"
    );
    Ok(Layout {
        central,
        length,
        count: count as usize,
        zip64,
    })
}

fn read_at<const N: usize>(reader: &mut (impl Read + Seek), position: u64) -> Result<[u8; N]> {
    reader.seek(SeekFrom::Start(position))?;
    let mut bytes = [0; N];
    reader.read_exact(&mut bytes)?;
    Ok(bytes)
}

fn fits_legacy(value: u64, real: u64, sentinel: u64) -> bool {
    value == sentinel || value == real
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

#[cfg(test)]
mod tests {
    use super::*;

    // Sparse byte stream for testing wide ZIP offsets without allocating or
    // reading gigabytes. The local header and central record are standard.
    struct Sparse {
        pos: u64,
        central_offset: u64,
        tail: Vec<u8>,
    }

    impl Read for Sparse {
        fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
            let count = self.len().saturating_sub(self.pos).min(bytes.len() as u64) as usize;
            let mut local = [0; 31];
            local[..4].copy_from_slice(b"PK\x03\x04");
            local[4..6].copy_from_slice(&20u16.to_le_bytes());
            local[26] = 1;
            local[30] = b'a';
            for byte in &mut bytes[..count] {
                *byte = if self.pos < local.len() as u64 {
                    local[self.pos as usize]
                } else if self.pos >= self.central_offset {
                    self.tail[(self.pos - self.central_offset) as usize]
                } else {
                    0
                };
                self.pos += 1;
            }
            Ok(count)
        }
    }

    impl Seek for Sparse {
        fn seek(&mut self, offset: SeekFrom) -> io::Result<u64> {
            let next = match offset {
                SeekFrom::Start(value) => Some(value),
                SeekFrom::End(delta) => self.len().checked_add_signed(delta),
                SeekFrom::Current(delta) => self.pos.checked_add_signed(delta),
            };
            self.pos = next.ok_or_else(|| io::Error::other("Invalid sparse seek"))?;
            Ok(self.pos)
        }
    }

    impl Sparse {
        fn len(&self) -> u64 {
            self.central_offset + self.tail.len() as u64
        }
    }

    fn header_fixture(entries: u64) -> Sparse {
        let central_offset = 5 * GIB;
        let mut tail = vec![0; 47 + 56 + 20 + 22];
        tail[..4].copy_from_slice(b"PK\x01\x02");
        tail[4..6].copy_from_slice(&0x0314u16.to_le_bytes());
        tail[6..8].copy_from_slice(&20u16.to_le_bytes());
        tail[28] = 1;
        tail[38..42].copy_from_slice(&(0o100644u32 << 16).to_le_bytes());
        tail[46] = b'a';
        let trailer = &mut tail[47..103];
        trailer[..4].copy_from_slice(b"PK\x06\x06");
        trailer[4..12].copy_from_slice(&44u64.to_le_bytes());
        trailer[12..14].copy_from_slice(&45u16.to_le_bytes());
        trailer[14..16].copy_from_slice(&45u16.to_le_bytes());
        trailer[24..32].copy_from_slice(&entries.to_le_bytes());
        trailer[32..40].copy_from_slice(&entries.to_le_bytes());
        trailer[40..48].copy_from_slice(&47u64.to_le_bytes());
        trailer[48..56].copy_from_slice(&central_offset.to_le_bytes());
        let locator = &mut tail[103..123];
        locator[..4].copy_from_slice(b"PK\x06\x07");
        locator[8..16].copy_from_slice(&(central_offset + 47).to_le_bytes());
        locator[16..20].copy_from_slice(&1u32.to_le_bytes());
        let footer = &mut tail[123..];
        footer[..4].copy_from_slice(b"PK\x05\x06");
        footer[8..10].copy_from_slice(&(entries.min(u64::from(u16::MAX)) as u16).to_le_bytes());
        footer[10..12].copy_from_slice(&(entries.min(u64::from(u16::MAX)) as u16).to_le_bytes());
        footer[12..20].fill(0xff);
        Sparse {
            pos: 0,
            central_offset,
            tail,
        }
    }

    #[test]
    fn zip64_central_offsets_are_validated_at_full_width() {
        let mut file = header_fixture(1);
        let size = file.len();
        let layout = preflight(&mut file, size).unwrap();
        assert_eq!(layout.central, 5 * GIB);
        assert!(layout.zip64);
        assert_eq!(layout.count, 1);
        let zip = zip::ZipArchive::new(&mut file).unwrap();
        assert_eq!(zip.central_directory_start(), layout.central);
    }

    #[test]
    fn zip64_rejects_excessive_count_and_moved_locator() {
        let mut file = header_fixture(MAX_FILES as u64 + 3);
        let size = file.len();
        assert!(
            preflight(&mut file, size)
                .unwrap_err()
                .to_string()
                .contains("bounds")
        );
        let mut file = header_fixture(1);
        let size = file.len();
        file.tail[111] ^= 1;
        assert!(
            preflight(&mut file, size)
                .unwrap_err()
                .to_string()
                .contains("locator")
        );
    }

    #[test]
    fn zip_writer_uses_a_zip64_footer_for_more_than_65535_members() {
        let mut writer = ZipWriter::new(io::Cursor::new(Vec::new()));
        for index in 0..=u16::MAX {
            writer
                .start_file(
                    format!("payload/{index}"),
                    write_options(CompressionMethod::Stored),
                )
                .unwrap();
        }
        let mut file = writer.finish().unwrap();
        let length = file.get_ref().len() as u64;
        let layout = preflight(&mut file, length).unwrap();
        assert!(layout.zip64);
        assert_eq!(layout.count, 65_536);
        let zip = zip::ZipArchive::new(file).unwrap();
        assert_eq!(zip.len(), layout.count);
    }
}
