use std::collections::BTreeSet;
use std::fs;
use std::io::{BufRead, BufReader, Read};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use anyhow::{Context, Result, bail, ensure};
use exewiz::{Recipe, Source, package as format};

use super::detect::{Kind, Project};
use super::{host_target, read_small, safe_stem};
use crate::dotnet;

struct Native<'a> {
    os: &'a str,
    arch: &'a str,
}

impl<'a> Native<'a> {
    fn new(target: &'a str) -> Result<Self> {
        ensure!(
            format::NATIVE_TARGETS.contains(&target),
            "A native project needs a native target"
        );
        let (os, arch) = target.split_once('-').context("Invalid native target")?;
        Ok(Self { os, arch })
    }

    fn filename(&self, name: &str) -> String {
        if self.os == "windows" {
            format!("{name}.exe")
        } else {
            name.into()
        }
    }

    fn rust_triple(&self) -> String {
        let cpu = if self.arch == "x64" {
            "x86_64"
        } else {
            "aarch64"
        };
        let suffix = match self.os {
            "windows"
                if cfg!(target_os = "windows") && cfg!(target_env = "gnu") && cpu == "x86_64" =>
            {
                "pc-windows-gnu"
            }
            "windows" => "pc-windows-msvc",
            "linux" => "unknown-linux-gnu",
            "macos" => "apple-darwin",
            _ => unreachable!(),
        };
        format!("{cpu}-{suffix}")
    }

    fn require_host(&self, tool: &str, target: &str) -> Result<()> {
        ensure!(
            target == host_target()?,
            "{tool} needs a {target} host for this adapter. Run ewiz stage there, then assemble the exports."
        );
        Ok(())
    }
}

pub(super) fn build(
    project: &Project,
    target: &str,
    scratch: &Path,
    recipe: &Recipe,
) -> Result<Source> {
    let platform = Native::new(target)?;
    let root = scratch.join("payload").join(target);
    fs::create_dir_all(&root)?;
    let work = scratch.join("work").join(target);
    fs::create_dir_all(&work)?;
    let name = safe_stem(&project.name);
    println!(
        "Preparing {target} from {}. Run builds only for projects you trust.",
        project.name
    );
    let entry = match &project.kind {
        Kind::Dotnet(path) => {
            let assembly = path
                .file_stem()
                .and_then(|name| name.to_str())
                .context(".csproj needs a UTF-8 filename")?;
            dotnet::stage_publish(path, target, &root, assembly, recipe)?
        }
        Kind::Cargo(path) => {
            let binary = cargo(path, &platform, &scratch.join("cargo"))?;
            let actual = binary
                .file_name()
                .and_then(|name| name.to_str())
                .context("Non-UTF-8 Cargo binary name")?;
            stage_executable(&binary, actual, &root, &platform, recipe)?
        }
        Kind::Go(path) => {
            let filename = platform.filename(&name);
            let binary = work.join(&filename);
            let go_os = if platform.os == "macos" {
                "darwin"
            } else {
                platform.os
            };
            let go_arch = if platform.arch == "x64" {
                "amd64"
            } else {
                "arm64"
            };
            command("go", path)
                .env("GOOS", go_os)
                .env("GOARCH", go_arch)
                .env("CGO_ENABLED", "0")
                .args(["build", "-trimpath", "-o"])
                .arg(&binary)
                .arg(".")
                .checked("Go build")?;
            stage_executable(&binary, &filename, &root, &platform, recipe)?
        }
        Kind::Cmake(path) => {
            platform.require_host("CMake", target)?;
            cmake(path, target, &platform, &work, &root)?
        }
        Kind::Python(path) => {
            platform.require_host("PyInstaller", target)?;
            python(path, &name, &platform, &work, &root, recipe)?
        }
        Kind::Java(path) => {
            platform.require_host("jpackage", target)?;
            java(path, &name, &platform, &work, &root)?
        }
        _ => bail!("This project does not build a native application"),
    };
    Ok(Source {
        target: target.into(),
        root,
        entry,
    })
}

pub(super) fn node(root: &Path) -> Result<Source> {
    let json: serde_json::Value =
        serde_json::from_str(&read_small(&root.join("package.json"), 256 * 1024)?)
            .context("Read package.json")?;
    let dist = root.join("dist");
    ensure!(
        json.pointer("/scripts/build")
            .and_then(serde_json::Value::as_str)
            .is_some(),
        "The Node adapter needs a trusted npm build script that writes a static dist/index.html. Pass an existing web export folder directly."
    );
    command("npm", root)
        .args(["run", "build"])
        .checked("npm run build")?;
    ensure!(
        dist.join("index.html").is_file(),
        "npm run build must produce dist/index.html for this adapter. Point ExeWiz at your finished static export if it uses another directory."
    );
    Ok(Source {
        target: "web".into(),
        root: dist,
        entry: "index.html".into(),
    })
}

fn cargo(manifest: &Path, platform: &Native<'_>, output: &Path) -> Result<PathBuf> {
    let folder = manifest.parent().context("Missing Cargo project folder")?;
    let mut cargo = command("cargo", folder);
    cargo
        .args([
            "build",
            "--release",
            "--bins",
            "--message-format=json-render-diagnostics",
            "--manifest-path",
        ])
        .arg(manifest)
        .args(["--target", &platform.rust_triple(), "--target-dir"])
        .arg(output)
        .stdout(Stdio::piped());
    if folder.join("Cargo.lock").is_file() {
        cargo.arg("--locked");
    }
    let mut child = cargo
        .spawn()
        .context("Start cargo build. Check the Rust toolchain, target and native linker.")?;
    let stdout = child.stdout.take().context("Cargo output unavailable")?;
    let mut executables = BTreeSet::new();
    let mut read_error = None;
    for line in BufReader::new(stdout).lines() {
        let line = match line {
            Ok(line) => line,
            Err(error) => {
                read_error = Some(error);
                break;
            }
        };
        if let Ok(value) = serde_json::from_str::<serde_json::Value>(&line) {
            if let Some(message) = value
                .pointer("/message/rendered")
                .and_then(serde_json::Value::as_str)
            {
                eprint!("{message}");
            }
            if value.get("reason").and_then(serde_json::Value::as_str) == Some("compiler-artifact")
                && value
                    .pointer("/target/kind")
                    .and_then(serde_json::Value::as_array)
                    .is_some_and(|kinds| kinds.iter().any(|k| k.as_str() == Some("bin")))
                && let Some(path) = value.get("executable").and_then(serde_json::Value::as_str)
            {
                executables.insert(PathBuf::from(path));
            }
        } else {
            eprintln!("{line}");
        }
    }
    let status = child.wait()?;
    if let Some(error) = read_error {
        return Err(error).context("Read Cargo build output");
    }
    ensure!(
        status.success(),
        "Cargo build failed for {} ({status})",
        platform.rust_triple()
    );
    ensure!(
        executables.len() == 1,
        "Cargo must produce exactly one executable. Export the intended binary and its runtime files separately."
    );
    let executable = executables
        .pop_first()
        .context("No Cargo executable was built")?;
    let actual = executable.canonicalize()?;
    ensure!(
        actual.starts_with(output.canonicalize()?),
        "Cargo executable is outside the release build directory"
    );
    Ok(actual)
}

fn cmake(
    project: &Path,
    target: &str,
    platform: &Native<'_>,
    work: &Path,
    root: &Path,
) -> Result<String> {
    let tree = work.join("build");
    command("cmake", project)
        .arg("-S")
        .arg(project)
        .arg("-B")
        .arg(&tree)
        .arg("-DCMAKE_BUILD_TYPE=Release")
        .checked("CMake configure")?;
    command("cmake", project)
        .arg("--build")
        .arg(&tree)
        .args(["--config", "Release"])
        .checked("CMake build")?;
    command("cmake", project)
        .arg("--install")
        .arg(&tree)
        .args(["--config", "Release", "--prefix"])
        .arg(root)
        .checked("CMake staged install")?;
    let marker = project.join(format!("ewiz-{target}.entry"));
    if marker.is_file() {
        let entry = read_small(&marker, 1024)?
            .trim_end_matches(['\r', '\n'])
            .to_owned();
        format::portable_path(&entry)?;
        ensure!(
            root.join(&entry).exists(),
            "The declared CMake entry was not installed"
        );
        return Ok(entry);
    }
    let mut candidates = Vec::new();
    for dir in [root.to_owned(), root.join("bin")] {
        if !dir.is_dir() {
            continue;
        }
        for item in fs::read_dir(dir)? {
            let path = item?.path();
            let kind = path.extension().and_then(|extension| extension.to_str());
            let matches = match platform.os {
                "windows" => {
                    path.is_file() && kind.is_some_and(|ext| ext.eq_ignore_ascii_case("exe"))
                }
                "macos" => path.is_dir() && kind == Some("app"),
                "linux" => path.is_file() && is_elf(&path),
                _ => false,
            };
            if matches {
                candidates.push(
                    path.strip_prefix(root)?
                        .to_str()
                        .context("Non-UTF-8 CMake output")?
                        .replace('\\', "/"),
                );
            }
        }
    }
    ensure!(
        candidates.len() == 1,
        "Expected one installed entry under the CMake root or bin folder. Name it explicitly in ewiz-{target}.entry."
    );
    Ok(candidates.remove(0))
}

fn is_elf(path: &Path) -> bool {
    let mut header = [0; 4];
    fs::File::open(path)
        .and_then(|mut file| file.read_exact(&mut header))
        .is_ok()
        && &header == b"\x7fELF"
}

fn python(
    path: &Path,
    name: &str,
    platform: &Native<'_>,
    work: &Path,
    root: &Path,
    recipe: &Recipe,
) -> Result<String> {
    ensure!(
        path.is_file(),
        "Choose a Python entry script, such as main.py"
    );
    let folder = path.parent().context("Missing Python project folder")?;
    let python = if cfg!(windows) { "python" } else { "python3" };
    let dist = work.join("dist");
    command(python, folder)
        .env("PYINSTALLER_CONFIG_DIR", work.join("cache"))
        .args([
            "-m",
            "PyInstaller",
            "--onefile",
            "--noconfirm",
            "--name",
            name,
            "--distpath",
        ])
        .arg(&dist)
        .arg("--workpath")
        .arg(work.join("build"))
        .arg("--specpath")
        .arg(work)
        .arg(path)
        .checked("PyInstaller build")?;
    let filename = platform.filename(name);
    stage_executable(&dist.join(&filename), &filename, root, platform, recipe)
}

fn java(
    path: &Path,
    name: &str,
    platform: &Native<'_>,
    work: &Path,
    root: &Path,
) -> Result<String> {
    let jar = if path.is_file() {
        ensure!(
            runnable_jar(path)?,
            "Choose a runnable JAR with Main-Class in its manifest"
        );
        path.to_owned()
    } else {
        let output = if path.join("pom.xml").is_file() {
            command("mvn", path)
                .args(["-B", "package", "-DskipTests"])
                .checked("Maven package")?;
            path.join("target")
        } else {
            command("gradle", path)
                .args(["--no-daemon", "jar"])
                .checked("Gradle jar")?;
            path.join("build/libs")
        };
        let mut jars = Vec::new();
        for found in fs::read_dir(output).context("Find project JARs")? {
            let found = found?.path();
            if found.extension().and_then(|extension| extension.to_str()) == Some("jar")
                && runnable_jar(&found)?
            {
                jars.push(found);
            }
        }
        ensure!(
            jars.len() == 1,
            "Expected exactly one runnable JAR. Build your self-contained JAR and pass it directly."
        );
        jars.remove(0)
    };
    let input = work.join("jar");
    fs::create_dir(&input)?;
    fs::copy(jar, input.join("app.jar"))?;
    let image = work.join("image");
    command("jpackage", work)
        .args(["--type", "app-image", "--input"])
        .arg(&input)
        .args(["--main-jar", "app.jar", "--name", name, "--dest"])
        .arg(&image)
        .checked("jpackage app image")?;
    if platform.os == "macos" {
        let app = format!("{name}.app");
        fs::rename(image.join(&app), root.join(&app))?;
        Ok(app)
    } else {
        let image = image.join(name);
        let entry = if platform.os == "windows" {
            platform.filename(name)
        } else {
            format!("bin/{name}")
        };
        for file in fs::read_dir(image)? {
            let file = file?;
            fs::rename(file.path(), root.join(file.file_name()))?;
        }
        Ok(entry)
    }
}

fn runnable_jar(path: &Path) -> Result<bool> {
    let mut archive = zip::ZipArchive::new(fs::File::open(path)?)?;
    let Ok(manifest) = archive.by_name("META-INF/MANIFEST.MF") else {
        return Ok(false);
    };
    let mut body = String::new();
    manifest.take(64 * 1024 + 1).read_to_string(&mut body)?;
    ensure!(body.len() <= 64 * 1024, "JAR manifest is too large");
    Ok(body
        .lines()
        .take_while(|line| !line.is_empty())
        .any(|line| {
            line.split_once(':').is_some_and(|(key, value)| {
                key.eq_ignore_ascii_case("Main-Class") && !value.trim().is_empty()
            })
        }))
}

fn stage_executable(
    binary: &Path,
    filename: &str,
    root: &Path,
    platform: &Native<'_>,
    recipe: &Recipe,
) -> Result<String> {
    ensure!(
        binary.is_file(),
        "Build did not create {}",
        binary.display()
    );
    format::portable_path(filename)?;
    if platform.os == "macos" {
        let name = format!("{filename}.app");
        let bundle = root.join(&name);
        let macos = bundle.join("Contents/MacOS");
        fs::create_dir_all(&macos)?;
        fs::copy(binary, macos.join(filename))?;
        dotnet::write_bundle(&bundle, filename, recipe)?;
        Ok(name)
    } else {
        fs::copy(binary, root.join(filename))?;
        Ok(filename.to_owned())
    }
}

fn command(program: &str, folder: &Path) -> Command {
    #[cfg(windows)]
    let program = {
        let wrapper = match program {
            "npm" => Some("npm.cmd"),
            "mvn" => Some("mvn.cmd"),
            "gradle" => Some("gradle.bat"),
            _ => None,
        };
        wrapper.map_or(program, |wrapper| {
            let exe = format!("{program}.exe");
            let native = std::env::var_os("PATH").is_some_and(|paths| {
                std::env::split_paths(&paths).any(|path| path.join(&exe).is_file())
            });
            if native { program } else { wrapper }
        })
    };
    let mut command = Command::new(program);
    command.current_dir(folder);
    command
}

trait CheckCommand {
    fn checked(&mut self, step: &str) -> Result<()>;
}

impl CheckCommand for Command {
    fn checked(&mut self, step: &str) -> Result<()> {
        let status = self
            .status()
            .with_context(|| format!("Start {step}. Check that the appropriate tool is on PATH"))?;
        ensure!(status.success(), "{step} failed ({status})");
        Ok(())
    }
}
