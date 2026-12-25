//! A fixed binary contract shared by all Tally implementations.
use super::App;
use anyhow::{Result, ensure};
use std::fs;

pub(super) fn fixture() -> (Vec<u8>, Vec<u8>) {
    let mut input = b"Wiz ".to_vec();
    input.extend_from_slice("Å雪🧭".as_bytes());
    input.resize(16, 0);
    let mut expected = input.clone();
    // Row-major 16 x 16 RGBA. Alpha visits every value once.
    for a in 0..=255u8 {
        let color = [(a % 16) * 17, (a / 16) * 17, 255 - a];
        input.extend(color);
        input.push(a);
        for channel in color {
            let value = u16::from(channel) * u16::from(a);
            expected.push(((value + 127) / 255) as u8);
        }
        expected.push(a);
    }
    // Ten milliseconds of signed little-endian mono PCM at 48 kHz. Include
    // negative odd values so a signed shift cannot masquerade as division.
    for i in 0..480i32 {
        let value = match i {
            0 => i16::MIN,
            1 => i16::MAX,
            2 => -1,
            3 => 1,
            _ => ((i % 48 - 24).abs() * 2001 - 24012) as i16,
        };
        input.extend(value.to_le_bytes());
        expected.extend((value / 2).to_le_bytes());
    }
    (input, expected)
}

pub(super) fn check(app: &App) -> Result<()> {
    let (input, expected) = fixture();
    let source = app.dir.path().join("input.bin");
    let result = app.dir.path().join("output.bin");
    if result.try_exists()? {
        fs::remove_file(&result)?;
    }
    fs::write(&source, &input[..input.len() - 1])?;
    let probe = || app.command().args(["0", "media"]).output();
    let invalid = probe()?;
    ensure!(
        invalid.status.code() == Some(2) && !result.try_exists()?,
        "Truncated media input must exit 2 without writing output"
    );
    fs::write(source, input)?;
    let out = probe()?;
    ensure!(
        out.status.success(),
        "Media probe failed: {}",
        String::from_utf8_lossy(&out.stderr)
    );
    let actual = fs::read(result)?;
    ensure!(actual.len() == expected.len(), "Incorrect media length");
    for (range, name) in [(0..16, "UTF-8"), (16..1040, "RGBA"), (1040..2000, "PCM")] {
        if let Some(offset) = range.into_iter().find(|&i| actual[i] != expected[i]) {
            anyhow::bail!(
                "{name} mismatch at byte {offset}: expected {}, got {}",
                expected[offset],
                actual[offset]
            );
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    #[test]
    fn known_pixels_and_signed_samples() {
        let (input, output) = super::fixture();
        assert_eq!(input.len(), 2000);
        assert_eq!(&output[16..20], &[0, 0, 0, 0]);
        assert_eq!(&output[528..532], &[0, 68, 64, 128]);
        assert_eq!(&output[1036..1040], &[255, 255, 0, 255]);
        assert_eq!(&output[1040..1048], &[0, 192, 255, 63, 0, 0, 0, 0]);
    }
}
