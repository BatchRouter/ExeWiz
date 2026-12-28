//! The human-readable qualification plan is the only inventory of test cases.
use super::{App, media, sdk};
use anyhow::{Context, Result, bail, ensure};
use serde::Serialize;
use std::{
    fs,
    io::Write,
    path::PathBuf,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
#[cfg(feature = "desktop")]
mod display;
mod network;
#[cfg(feature = "desktop")]
mod render;

pub(super) const PLAN: &str = include_str!("../../research/reports/EWZ platform qualification.md");
pub(super) const SHADER: &str = include_str!("suite/morph.frag");

#[derive(Serialize, Clone)]
struct Case {
    id: &'static str,
    area: &'static str,
    name: &'static str,
    evidence: &'static str,
    expected: &'static str,
    status: &'static str,
    ms: Option<f64>,
    detail: String,
}

fn cases() -> Vec<Case> {
    PLAN.lines()
        .filter_map(|line| {
            let parts: Vec<_> = line
                .strip_prefix("| ")?
                .strip_suffix(" |")?
                .split(" | ")
                .collect();
            let [id, area, name, evidence, expected] = parts.as_slice() else {
                return None;
            };
            if !id.ends_with(|c: char| c.is_ascii_digit()) {
                return None;
            }
            let status = match *evidence {
                "Device" => "device",
                "Permission" => "permission",
                "Lab" => "planned",
                _ => "untested",
            };
            Some(Case {
                id,
                area,
                name,
                evidence,
                expected,
                status,
                ms: None,
                detail: String::new(),
            })
        })
        .collect()
}

#[derive(Serialize, Clone)]
struct Report {
    schema: &'static str,
    platform: String,
    language: &'static str,
    execution: &'static str,
    package_sha256: String,
    build_ms: f64,
    started_unix_ms: u128,
    sdk: &'static str,
    cases: Vec<Case>,
    graphics: Option<serde_json::Value>,
    qualified: bool,
}
impl Report {
    fn new(app: &App) -> Result<Self> {
        Ok(Self {
            schema: "ewz-qualification-1",
            platform: crate::package::host_target()?,
            language: app.language,
            execution: app.engine,
            package_sha256: app.digest.clone(),
            build_ms: app.build_ms,
            started_unix_ms: SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
            sdk: sdk::VERSION,
            cases: cases(),
            graphics: None,
            qualified: false,
        })
    }
    #[cfg(feature = "desktop")]
    fn record(&mut self, id: &str, result: Result<String>, ms: f64) {
        let item = self.cases.iter_mut().find(|c| c.id == id).unwrap();
        item.ms = Some(ms);
        (item.status, item.detail) = match result {
            Ok(note) => ("pass", note),
            Err(e) => ("fail", format!("{e:#}")),
        };
    }
    fn count(&self, status: &str) -> usize {
        self.cases.iter().filter(|c| c.status == status).count()
    }
    fn save(&self, output: &Option<PathBuf>) -> Result<PathBuf> {
        let path = match output {
            Some(p) => p.clone(),
            None => {
                let folder = crate::home()?.join("reports");
                fs::create_dir_all(&folder)?;
                folder.join(format!(
                    "suite-{}-{}.json",
                    self.language, self.started_unix_ms
                ))
            }
        };
        let parent = path
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(std::path::Path::new("."));
        let mut file = tempfile::NamedTempFile::new_in(parent)?;
        serde_json::to_writer_pretty(&mut file, self)?;
        file.flush()?;
        wiz_base::save::persist_new(file.into_temp_path(), &path)
            .context("Choose a new report filename")?;
        println!(
            "{} {} • {} passed, {} failed, {} outstanding • {}",
            self.language,
            self.platform,
            self.count("pass"),
            self.count("fail"),
            self.cases.len() - self.count("pass") - self.count("fail"),
            path.display()
        );
        Ok(path)
    }
}

pub(super) fn run(app: App, headless: bool, auto: bool, report: Option<PathBuf>) -> Result<()> {
    if let Some(path) = &report {
        ensure!(!path.try_exists()?, "Choose a new report filename");
    }
    if headless {
        let mut result = Report::new(&app)?;
        exercise(&app, &mut result);
        result.save(&report)?;
        ensure!(
            result.count("fail") == 0,
            "One or more automated checks failed"
        );
        return Ok(());
    }
    #[cfg(feature = "desktop")]
    return display::open(app, auto, report);
    #[cfg(not(feature = "desktop"))]
    {
        let _ = auto;
        bail!("Use --headless or build with desktop support")
    }
}

fn exercise(app: &App, report: &mut Report) {
    for item in &mut report.cases {
        if !matches!(item.evidence, "Language" | "Host") {
            continue;
        }
        if item.id == "B02" && !app.prefix.is_empty() {
            item.status = "runtime";
            item.detail = app.engine.to_owned();
            continue;
        }
        let start = Instant::now();
        let result = probe(app, item.id);
        item.ms = Some(start.elapsed().as_secs_f64() * 1000.);
        (item.status, item.detail) = match result {
            Ok(note) => ("pass", note),
            Err(err) => ("fail", format!("{err:#}")),
        };
    }
}

fn probe(app: &App, id: &str) -> Result<String> {
    match id {
        "B01" => return Ok(app.digest.clone()),
        "B02" => {
            crate::package::check_compiler_output(&app.program)?;
            return Ok(app.engine.into());
        }
        "L01" => {
            let mut n = 0;
            for (action, expected) in [("add", 1), ("add", 2), ("undo", 1), ("reset", 0)] {
                n = app.step(n, action)?;
                ensure!(n == expected, "{action} returned {n}");
            }
        }
        "L02" => ensure!(
            app.step(0, "undo")? == 0 && app.step(999, "add")? == 999,
            "Incorrect limit"
        ),
        "L07" => {
            let record = serde_json::json!({"Å雪🧭":[null,true,9007199254740993u64]});
            ensure!(
                serde_json::from_slice::<serde_json::Value>(&serde_json::to_vec(&record)?)?
                    == record
                    && serde_json::from_str::<serde_json::Value>("{").is_err(),
                "Invalid JSON round trip"
            );
        }
        "S01" => {
            for value in ["42", "Å雪🧭 999"] {
                sdk::write_save(&app.env, "suite-check", value)?;
                ensure!(
                    sdk::read_save(&app.env, "suite-check")?.as_deref() == Some(value),
                    "Incorrect save"
                );
            }
        }
        "S02" => {
            for slot in ["../escape", "", "a/b", "a\\b"] {
                ensure!(
                    sdk::read_save(&app.env, slot).is_err(),
                    "Invalid slot accepted"
                );
            }
        }
        "S03" => {
            let dir = tempfile::tempdir_in(app.dir.path())?;
            let a = dir.path().join("Å 雪.bin");
            let b = dir.path().join("🧭 2.bin");
            let bytes: Vec<_> = (0..=255u8).collect();
            fs::write(&a, &bytes)?;
            fs::rename(&a, &b)?;
            ensure!(fs::read(&b)? == bytes && !a.exists(), "File changed");
            fs::remove_file(b)?;
        }
        "S05" | "S04" | "L03" | "A01" | "G05" => {
            let (input, expected) = media::fixture();
            let output = app.dir.path().join("output.bin");
            if output.try_exists()? {
                fs::remove_file(&output)?;
            }
            let n = input.len() - usize::from(id == "S05");
            fs::write(app.dir.path().join("input.bin"), &input[..n])?;
            let result = app.command().args(["0", "media"]).output()?;
            if id == "S05" {
                ensure!(
                    result.status.code() == Some(2) && !output.try_exists()?,
                    "Short input accepted"
                );
            } else {
                ensure!(result.status.success(), "Media command failed");
                let bytes = fs::read(&output)?;
                ensure!(bytes.len() == expected.len(), "Unexpected length");
                match id {
                    "S04" => ensure!(bytes[..16] == expected[..16], "UTF-8 bytes changed"),
                    "G05" => ensure!(
                        bytes[16..1040] == expected[16..1040],
                        "Premultiplied RGBA mismatch"
                    ),
                    "L03" => {
                        for (a, b) in input[1040..]
                            .as_chunks::<2>()
                            .0
                            .iter()
                            .zip(bytes[1040..].as_chunks::<2>().0.iter())
                        {
                            let x = i16::from_le_bytes([a[0], a[1]]);
                            ensure!(
                                i16::from_le_bytes([b[0], b[1]])
                                    == (f64::from(x) * 0.5).trunc() as i16,
                                "Invalid signed division"
                            );
                        }
                    }
                    _ => ensure!(bytes[1040..] == expected[1040..], "PCM mismatch"),
                }
            }
        }
        "P01" => {
            let out = app.command().args(["0", "unknown"]).output()?;
            ensure!(
                out.status.code() == Some(2) && out.stdout.is_empty(),
                "Incorrect error behavior"
            );
        }
        "P02" => std::thread::scope(|s| -> Result<()> {
            let tasks: Vec<_> = [2, 32, 998]
                .into_iter()
                .map(|n| s.spawn(move || app.step(n, "add")))
                .collect();
            for (task, answer) in tasks.into_iter().zip([3, 33, 999]) {
                ensure!(
                    task.join()
                        .map_err(|_| anyhow::anyhow!("Worker panicked"))??
                        == answer,
                    "Concurrent output mismatch"
                );
            }
            Ok(())
        })?,
        "P03" => {
            let t = Instant::now();
            std::thread::sleep(Duration::from_millis(12));
            let dt = t.elapsed();
            ensure!(dt >= Duration::from_millis(11), "Clock moved backwards");
            return Ok(format!("{:.2} ms", dt.as_secs_f64() * 1000.));
        }
        "P04" => {
            let (tx, rx) = std::sync::mpsc::sync_channel(4);
            std::thread::scope(|s| {
                for i in 0..4 {
                    let tx = tx.clone();
                    s.spawn(move || tx.send(i).unwrap());
                }
            });
            drop(tx);
            let mut data: Vec<_> = rx.into_iter().collect();
            data.sort();
            ensure!(data == [0, 1, 2, 3], "Message loss");
        }
        "G06" => {
            let rgba = &media::fixture().0[16..1040];
            ensure!(
                png_roundtrip(16, 16, rgba)? == rgba
                    && png::Decoder::new(std::io::Cursor::new(b"bad"))
                        .read_info()
                        .is_err(),
                "Incorrect PNG decode"
            );
        }
        "N12" => return network::language(app),
        code if code.starts_with('N') => return network::check(code),
        _ => bail!("Missing implementation for {id}"),
    }
    Ok(String::new())
}

fn png_roundtrip(w: u32, h: u32, rgba: &[u8]) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    {
        let mut encoder = png::Encoder::new(&mut bytes, w, h);
        encoder.set_color(png::ColorType::Rgba);
        encoder.set_depth(png::BitDepth::Eight);
        encoder.write_header()?.write_image_data(rgba)?;
    }
    let mut reader = png::Decoder::new(std::io::Cursor::new(bytes)).read_info()?;
    let mut out = vec![0; rgba.len()];
    let info = reader.next_frame(&mut out)?;
    ensure!(
        (info.width, info.height, info.buffer_size()) == (w, h, rgba.len()),
        "Unexpected image size"
    );
    Ok(out)
}

#[cfg(test)]
mod tests {
    #[test]
    fn catalog_has_unique_identifiers() {
        let cases = super::cases();
        assert_eq!(cases.len(), 83);
        assert_eq!(
            cases
                .iter()
                .map(|c| c.id)
                .collect::<std::collections::BTreeSet<_>>()
                .len(),
            cases.len()
        );
        assert!(cases.iter().all(|c| !c.expected.is_empty()));
    }
}
