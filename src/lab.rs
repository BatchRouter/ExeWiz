//! Fixed Tally samples and separate developer commands for reviewed native source.
use crate::{Entry, Info, sdk};
use anyhow::{Context, Result, ensure};
use clap::{Args, Subcommand};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::fs;
use std::io::{Cursor, Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;
use zip::{ZipArchive, ZipWriter, write::SimpleFileOptions};

mod media;
mod project;
mod source;
mod suite;
#[cfg(feature = "desktop")]
mod window;

#[derive(Args)]
pub struct Lab {
    #[command(subcommand)]
    action: Action,
}

#[derive(Subcommand)]
enum Action {
    /// Write eight reviewed platform test packages into a new directory.
    PackSuite { directory: PathBuf },
    /// Open the platform tests, or run the non-graphical checks in CI.
    Suite {
        package: PathBuf,
        #[arg(long)]
        headless: bool,
        #[arg(long, conflicts_with = "headless")]
        auto: bool,
        #[arg(long)]
        report: Option<PathBuf>,
    },
    /// Bundle an unchanged, clean source tree without injecting an SDK.
    PackProject { directory: PathBuf, output: PathBuf },
    /// Use a separate trusted build recipe. Runs source with your permissions, without a sandbox.
    RunProject {
        package: PathBuf,
        #[arg(long)]
        sha256: String,
        #[arg(long)]
        recipe: PathBuf,
        #[arg(last = true)]
        args: Vec<OsString>,
    },
    /// Package one trusted .rs, .c, .cpp, .cs or .go file for a local native compiler.
    PackSource { source: PathBuf, output: PathBuf },
    /// Compile reviewed source without running it. Only use trusted code.
    CompileSource {
        package: PathBuf,
        #[arg(long)]
        sha256: String,
        output: PathBuf,
    },
    /// Compile and run trusted source once with your account's permissions. No sandbox.
    RunSource {
        package: PathBuf,
        #[arg(long)]
        sha256: String,
        #[arg(last = true)]
        args: Vec<OsString>,
    },
    /// Package a trusted single-file Go program with no third-party dependencies.
    PackGo { source: PathBuf, output: PathBuf },
    /// Compile reviewed Go source with the local toolchain. Never runs the result.
    CompileGo {
        package: PathBuf,
        #[arg(long)]
        sha256: String,
        output: PathBuf,
    },
    /// Write one source-only .ewz per SDK helper to a new folder.
    Pack { directory: PathBuf },
    /// Compile and exercise one sample, including error and save checks.
    Check { package: PathBuf },
    /// Open the shared native window with a selected sample.
    #[cfg(feature = "desktop")]
    Open { package: PathBuf },
}

struct Sample {
    language: &'static str,
    files: &'static [(&'static str, &'static str)],
}

// Only reviewed project files reach a compiler. Keep the entry first.
// Project tests and build outputs are deliberately outside the runtime archive.
macro_rules! project {
    ($lang:literal, $($file:literal),+ $(,)?) => {
        Sample {
            language: $lang,
            files: &[$(($file, include_str!(concat!("../tests/apps/", $lang, "/", $file)))),+],
        }
    };
}

const SAMPLES: &[Sample] = &[
    project!(
        "rust",
        "src/main.rs",
        "Cargo.toml",
        "assets/counter/limit.txt",
        "src/counter.rs",
        "src/exewiz_sdk.rs",
        "src/media.rs",
    ),
    project!(
        "go",
        "main.go",
        "assets/counter/limit.txt",
        "exewizsdk/exewizsdk.go",
        "go.mod",
        "internal/counter/counter.go",
        "internal/media/media.go",
    ),
    project!(
        "c",
        "src/main.c",
        "CMakeLists.txt",
        "assets/counter/limit.txt",
        "src/app/counter.h",
        "src/app/media.h",
        "src/c/exewiz_sdk.h",
        "src/http_probe.h",
    ),
    project!(
        "cpp",
        "src/main.cpp",
        "CMakeLists.txt",
        "assets/counter/limit.txt",
        "src/app/counter.h",
        "src/app/media.h",
        "src/c/exewiz_sdk.h",
        "src/cpp/exewiz_sdk.hpp",
        "src/http_probe.h",
    ),
    project!(
        "csharp",
        "src/Program.cs",
        "Tally.csproj",
        "assets/counter/limit.txt",
        "src/App/Counter.cs",
        "src/App/Media.cs",
        "src/ExeWizSdk.cs",
    ),
    project!(
        "java",
        "src/Tally.java",
        "assets/counter/limit.txt",
        "sources.txt",
        "src/ExeWizSdk.java",
        "src/app/Counter.java",
        "src/app/Media.java",
    ),
    project!(
        "python",
        "src/main.py",
        "assets/counter/limit.txt",
        "pyproject.toml",
        "src/app/__init__.py",
        "src/app/counter.py",
        "src/app/media.py",
        "src/exewiz_sdk.py",
    ),
    project!(
        "js",
        "src/main.mjs",
        "assets/counter/limit.txt",
        "package.json",
        "src/app/counter.mjs",
        "src/app/media.mjs",
        "src/exewiz-sdk.mjs",
    ),
];

impl Sample {
    fn archive(&self, suite: bool) -> Result<Vec<u8>> {
        let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
        // The ZIP writer defaults to a different creator OS on Windows.
        // Match the suite packer so a reviewed sample has one digest everywhere.
        let options = SimpleFileOptions::default()
            .system(zip::System::Unix)
            .compression_method(zip::CompressionMethod::Stored)
            .last_modified_time(zip::DateTime::default());
        zip.start_file("manifest.json", options)?;
        serde_json::to_writer(
            &mut zip,
            &serde_json::json!({"format":"ewz-sdk-lab-1","sdk":sdk::VERSION,"language":self.language,"entry":self.files[0].0,"name":if suite {"Platform tests"} else {"Tally"}}),
        )?;
        for &(name, source) in self.files {
            zip.start_file(name, options)?;
            zip.write_all(source.replace("\r\n", "\n").as_bytes())?;
        }
        if suite {
            for (file, data) in [
                ("morph.frag", suite::SHADER),
                ("qualification.md", suite::PLAN),
            ] {
                zip.start_file(file, options)?;
                zip.write_all(data.replace("\r\n", "\n").as_bytes())?;
            }
        }
        Ok(zip.finish()?.into_inner())
    }
}

impl Lab {
    pub fn run(self) -> Result<Option<std::process::ExitStatus>> {
        let suite_mode = matches!(&self.action, Action::PackSuite { .. });
        match self.action {
            Action::Suite {
                package,
                headless,
                auto,
                report,
            } => suite::run(App::compile(&package)?, headless, auto, report)?,
            Action::PackProject { directory, output } => project::pack(&directory, &output)?,
            Action::RunProject {
                package,
                sha256,
                recipe,
                args,
            } => return project::run(&package, &sha256, &recipe, &args).map(Some),
            Action::PackSource { source, output } => source::pack(&source, &output, false)?,
            Action::PackGo { source, output } => source::pack(&source, &output, true)?,
            Action::CompileSource {
                package,
                sha256,
                output,
            } => source::compile(&package, &sha256, &output, false)?,
            Action::CompileGo {
                package,
                sha256,
                output,
            } => source::compile(&package, &sha256, &output, true)?,
            Action::RunSource {
                package,
                sha256,
                args,
            } => return source::run(&package, &sha256, &args).map(Some),
            Action::Pack { directory } | Action::PackSuite { directory } => {
                fs::create_dir(&directory).context("Choose a new output directory")?;
                for sample in SAMPLES {
                    let title = if suite_mode { "Suite" } else { "Tally" };
                    let path = directory.join(format!("{title}-{}.ewz", sample.language));
                    let bytes = sample.archive(suite_mode)?;
                    fs::write(&path, &bytes)?;
                    println!(
                        "{}  {}",
                        hex::encode(Sha256::digest(&bytes)),
                        path.display()
                    );
                }
            }
            Action::Check { package } => {
                let app = App::compile(&package)?;
                for (n, action, expected) in [
                    (0, "add", 1),
                    (1, "add", 2),
                    (2, "undo", 1),
                    (0, "undo", 0),
                    (999, "add", 999),
                    (42, "reset", 0),
                ] {
                    ensure!(
                        app.step(n, action)? == expected,
                        "Unexpected {action} result for {n}"
                    );
                }
                let invalid = app.command().args(["0", "unknown"]).output()?;
                ensure!(
                    invalid.status.code() == Some(2) && invalid.stdout.is_empty(),
                    "Unknown event must exit 2 without a result"
                );
                media::check(&app)?;
                // Exercise the runtime path in the disposable extracted project.
                // A constant compiled into the counter would miss both failures.
                let limit = app.dir.path().join("assets/counter/limit.txt");
                fs::write(&limit, b"007\n")?;
                ensure!(
                    app.step(7, "add")? == 7,
                    "Counter ignored its bundled limit"
                );
                fs::remove_file(limit)?;
                let missing = app.command().args(["0", "add"]).output()?;
                ensure!(
                    missing.status.code() == Some(2) && missing.stdout.is_empty(),
                    "A missing counter limit must exit 2 without a result"
                );
                // SDK storage is derived from the app ID, never a caller-supplied path.
                sdk::write_save(&app.env, "lab-check", "42")?;
                ensure!(
                    sdk::read_save(&app.env, "lab-check")?.as_deref() == Some("42"),
                    "Save round trip failed"
                );
                println!(
                    "PASS {} ({}) on {}: six transitions, changed and missing assets, invalid event, UTF-8 bytes, RGBA, PCM, truncated input, SDK save and reload",
                    app.language,
                    app.engine,
                    crate::package::host_target()?
                );
            }
            #[cfg(feature = "desktop")]
            Action::Open { package } => App::compile(&package)?.open()?,
        }
        Ok(None)
    }
}

struct App {
    #[cfg(feature = "desktop")]
    suite: bool,
    build_ms: f64,
    digest: String,
    dir: tempfile::TempDir,
    env: BTreeMap<String, OsString>,
    language: &'static str,
    engine: &'static str,
    program: PathBuf,
    prefix: Vec<&'static str>,
}

/// Only byte-identical built-in fixtures qualify for the lab prompt.
pub fn sample_language(path: &Path) -> Option<&'static str> {
    let meta = path.symlink_metadata().ok()?;
    if !meta.is_file() || meta.len() > 65536 {
        return None;
    }
    read_sample(path).ok().map(|(sample, _)| sample.language)
}

/// The desktop asks for explicit build permission before calling this function.
#[cfg(feature = "desktop")]
pub fn open_sample(path: &Path, expected: &str) -> Result<()> {
    let (sample, bytes) = read_sample(path)?;
    ensure!(
        sample.language == expected,
        "The sample changed after review"
    );
    App::build(sample, bytes)?.open()
}

fn read_sample(path: &Path) -> Result<(&'static Sample, Vec<u8>)> {
    ensure!(
        crate::package::is_package(path) && path.symlink_metadata()?.is_file(),
        "Select a regular .ewz sample"
    );
    let mut bytes = Vec::new();
    fs::File::open(path)?.take(65537).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= 65536, "Sample exceeds the lab limit");
    // Compare the entire input before parsing ZIP or invoking a compiler.
    let mut known = None;
    for sample in SAMPLES {
        if sample.archive(false)? == bytes || sample.archive(true)? == bytes {
            known = Some(sample);
            break;
        }
    }
    let sample = known.context(
        "Unrecognized package. Only unchanged samples generated by this build of ewiz lab pack are accepted",
    )?;
    Ok((sample, bytes))
}

/// Run a single event and share the visible tally with the desktop.
pub fn terminal_sample(path: &Path, expected: &str, args: &[OsString]) -> Result<u16> {
    let (sample, bytes) = read_sample(path)?;
    ensure!(
        sample.language == expected,
        "The sample changed after review"
    );
    let [action] = args else {
        anyhow::bail!("Pass one Tally action: add, undo or reset");
    };
    let event = action.to_str().context("Expected a Tally action")?;
    ensure!(
        matches!(event, "add" | "undo" | "reset"),
        "Expected add, undo or reset"
    );
    let app = App::build(sample, bytes)?;
    app.apply(app.count()?, event)
}

impl App {
    #[cfg(feature = "desktop")]
    fn open(self) -> Result<()> {
        if self.suite {
            suite::run(self, false, false, None)
        } else {
            window::open(self)
        }
    }

    fn count(&self) -> Result<u16> {
        let n = sdk::read_save(&self.env, "tally")?
            .as_deref()
            .unwrap_or("0")
            .parse()?;
        ensure!(n <= 999, "Saved tally is out of range");
        Ok(n)
    }

    fn apply(&self, count: u16, event: &str) -> Result<u16> {
        let next = self.step(count, event)?;
        sdk::write_save(&self.env, "tally", &next.to_string())?;
        Ok(next)
    }

    fn compile(path: &Path) -> Result<Self> {
        let (sample, bytes) = read_sample(path)?;
        Self::build(sample, bytes)
    }

    fn build(sample: &Sample, bytes: Vec<u8>) -> Result<Self> {
        let start = std::time::Instant::now();
        let suite = bytes == sample.archive(true)?;
        let dir = tempfile::Builder::new().prefix("ewiz-lab-").tempdir()?;
        let root = dir.path();
        let mut archive = ZipArchive::new(Cursor::new(&bytes))?;
        for &(name, _) in sample.files {
            let path = root.join(name);
            fs::create_dir_all(path.parent().unwrap())?;
            std::io::copy(&mut archive.by_name(name)?, &mut fs::File::create(path)?)?;
        }
        let language = sample.language;
        let mut program = root.join(format!("Tally{}", std::env::consts::EXE_SUFFIX));
        let mut prefix = vec![];
        let mut engine = "native";
        let build = |cmd: &mut Command| -> Result<()> {
            let name = cmd.get_program().to_string_lossy().into_owned();
            let status = cmd
                .current_dir(root)
                .stdout(std::process::Stdio::from(std::io::stderr()))
                .status()
                .with_context(|| format!("Install the {name} toolchain for {language}"))?;
            ensure!(status.success(), "{name} failed for {language} ({status})");
            Ok(())
        };
        match language {
            "rust" | "go" | "c" | "cpp" => {
                let native = source::Language::from_path(Path::new(sample.files[0].0))?;
                build(&mut native.compiler_for(&program, sample.files[0].0))?;
            }
            "csharp" => {
                build(Command::new("dotnet").args([
                    "publish",
                    "Tally.csproj",
                    "-c",
                    "Release",
                    "-o",
                    "out",
                ]))?;
                program = root.join("out").join(program.file_name().unwrap());
            }
            "java" => {
                build(Command::new("javac").args(["-d", ".", "@sources.txt"]))?;
                let tool = if cfg!(windows) {
                    "native-image.cmd"
                } else {
                    "native-image"
                };
                build(Command::new(tool).args(["-Ob", "-cp", ".", "Tally", "-o", "Tally"]))?;
                engine = "native, GraalVM";
            }
            "python" => {
                program = if cfg!(windows) { "python" } else { "python3" }.into();
                prefix = vec!["-E", "-s", "src/main.py"];
                engine = "Python compatibility";
            }
            "js" => {
                program = "node".into();
                prefix = vec!["src/main.mjs"];
                engine = "Node compatibility";
            }
            _ => unreachable!(),
        }
        if prefix.is_empty() {
            crate::package::check_compiler_output(&program)
                .context("Compiler output does not match this host")?;
        }
        let target = crate::package::host_target()?;
        let info = Info {
            format: "ewz-sdk-lab-1".into(),
            id: format!(
                "org.exewiz.lab.{}.{language}",
                if suite { "suite" } else { "tally" }
            ),
            name: "Tally".into(),
            version: "1.0.0".into(),
            mode: "run".into(),
            update: None,
            signer: None,
            targets: vec![target.clone()],
            digest: hex::encode(Sha256::digest(&bytes)),
        };
        let env = sdk::environment(
            &info,
            &Entry {
                path: root.join(sample.files[0].0),
                target,
            },
        )?;
        Ok(Self {
            build_ms: start.elapsed().as_secs_f64() * 1000.0,
            digest: info.digest,
            #[cfg(feature = "desktop")]
            suite,
            dir,
            env,
            language,
            engine,
            program,
            prefix,
        })
    }

    fn command(&self) -> Command {
        let mut cmd = Command::new(&self.program);
        cmd.current_dir(self.dir.path())
            .envs(&self.env)
            .args(&self.prefix);
        cmd
    }

    fn step(&self, count: u16, event: &str) -> Result<u16> {
        let out = self.command().arg(count.to_string()).arg(event).output()?;
        ensure!(
            out.status.success(),
            "{} sample failed: {}",
            self.language,
            String::from_utf8_lossy(&out.stderr)
        );
        let n = std::str::from_utf8(&out.stdout)?.trim().parse::<u16>()?;
        ensure!(n <= 999, "Invalid counter value");
        Ok(n)
    }
}
