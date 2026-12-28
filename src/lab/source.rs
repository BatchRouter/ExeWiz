//! Explicit, digest-gated developer builds. Never entered through a file association.
use super::*;
use std::io::Read;

const LIMIT: u64 = 256 * 1024;
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Language {
    Go,
    Rust,
    C,
    Cpp,
    CSharp,
}

impl Language {
    pub(super) fn from_path(path: &Path) -> Result<Self> {
        match path.extension().and_then(|ext| ext.to_str()) {
            Some("go") => Ok(Self::Go),
            Some("rs") => Ok(Self::Rust),
            Some("c") => Ok(Self::C),
            Some("cpp") => Ok(Self::Cpp),
            Some("cs") => Ok(Self::CSharp),
            _ => anyhow::bail!("Expected a .go, .rs, .c, .cpp or .cs source file"),
        }
    }

    fn file(self) -> &'static str {
        match self {
            Self::Go => "main.go",
            Self::Rust => "main.rs",
            Self::C => "main.c",
            Self::Cpp => "main.cpp",
            Self::CSharp => "main.cs",
        }
    }

    fn manifest(self) -> &'static [u8] {
        match self {
            // Keep the original Go packages byte-for-byte compatible.
            Self::Go => br#"{"format":"ewz-go-lab-1","entry":"main.go","language":"go","dependencies":"stdlib"}"#,
            Self::Rust => br#"{"format":"ewz-source-lab-1","entry":"main.rs","language":"rust","edition":"2021","dependencies":"stdlib"}"#,
            Self::C => br#"{"format":"ewz-source-lab-1","entry":"main.c","language":"c","standard":"c17","dependencies":"stdlib"}"#,
            Self::CSharp => br#"{"format":"ewz-source-lab-1","entry":"main.cs","language":"csharp","framework":"net10.0","publish":"native-aot","dependencies":"stdlib"}"#,
            Self::Cpp => br#"{"format":"ewz-source-lab-1","entry":"main.cpp","language":"cpp","standard":"c++17","dependencies":"stdlib"}"#,
        }
    }

    fn compiler(self, output: &Path) -> Command {
        self.compiler_for(output, self.file())
    }

    pub(super) fn compiler_for(self, output: &Path, entry: &str) -> Command {
        let mut cmd = match self {
            Self::Go => {
                let mut go = go_compiler();
                go.arg(output).arg(".");
                return go;
            }
            Self::Rust => {
                let mut rust = Command::new("rustc");
                rust.args(["--edition=2021", "-O"]);
                rust
            }
            Self::CSharp => {
                let mut dotnet = Command::new("dotnet");
                dotnet
                    .env("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
                    .env("DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE", "true")
                    .args([
                        "publish",
                        "app.csproj",
                        "-c",
                        "Release",
                        "-o",
                        "out",
                        "--source",
                        "empty-feed",
                        "-p:NuGetAudit=false",
                        "-p:ImportDirectoryBuildProps=false",
                        "-p:ImportDirectoryBuildTargets=false",
                        "-p:UseSharedCompilation=false",
                    ]);
                return dotnet;
            }
            Self::C | Self::Cpp => {
                let cpp = self == Self::Cpp;
                if cfg!(windows) {
                    let mut cl = Command::new("cl");
                    cl.env_remove("CL")
                        .env_remove("_CL_")
                        .args(["/nologo", "/O2", "/utf-8"]);
                    if cpp {
                        cl.args(["/EHsc", "/std:c++17"]);
                    } else {
                        cl.arg("/std:c17");
                    }
                    let mut dest = OsString::from("/Fe:");
                    dest.push(output);
                    cl.arg(entry).arg(dest);
                    return cl;
                }
                let mut cc = Command::new(if cpp { "c++" } else { "cc" });
                cc.args(["-O2", if cpp { "-std=c++17" } else { "-std=c17" }]);
                cc
            }
        };
        cmd.arg(entry).arg("-o").arg(output);
        cmd
    }
}

fn regular(path: &Path) -> Result<Vec<u8>> {
    ensure!(
        path.symlink_metadata()?.is_file(),
        "Expected an ordinary file"
    );
    let mut bytes = vec![];
    fs::File::open(path)?
        .take(LIMIT + 1)
        .read_to_end(&mut bytes)?;
    ensure!(bytes.len() as u64 <= LIMIT, "Lab file exceeds 256 KiB");
    Ok(bytes)
}

fn archive(language: Language, code: &str) -> Result<Vec<u8>> {
    ensure!(
        !code.trim().is_empty() && !code.contains('\0'),
        "Expected nonempty source"
    );
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default()
        .system(zip::System::Unix)
        .compression_method(zip::CompressionMethod::Stored)
        .last_modified_time(zip::DateTime::default());
    zip.start_file("manifest.json", options)?;
    zip.write_all(language.manifest())?;
    zip.start_file(language.file(), options)?;
    zip.write_all(code.replace("\r\n", "\n").as_bytes())?;
    let data = zip.finish()?.into_inner();
    ensure!(data.len() as u64 <= LIMIT, "Lab archive exceeds 256 KiB");
    Ok(data)
}

pub(super) fn pack(source: &Path, output: &Path, go_only: bool) -> Result<()> {
    ensure!(
        crate::package::is_package(output),
        "Expected an .ewz output"
    );
    let language = if go_only {
        Language::Go
    } else {
        Language::from_path(source)?
    };
    let bytes = archive(language, std::str::from_utf8(&regular(source)?)?)?;
    fs::File::create_new(output)?.write_all(&bytes)?;
    println!(
        "{}  {}",
        hex::encode(Sha256::digest(&bytes)),
        output.display()
    );
    Ok(())
}

fn read_code(bytes: &[u8], expected: &str) -> Result<(Language, String)> {
    ensure!(
        hex::encode(Sha256::digest(bytes)) == expected,
        "Review the package digest before building"
    );
    let mut zip = ZipArchive::new(Cursor::new(bytes))?;
    ensure!(
        zip.len() == 2,
        "Expected only manifest.json and one source file"
    );
    let language = Language::from_path(Path::new(zip.by_index(1)?.name()?.as_ref()))?;
    let mut code = String::new();
    let entry = zip.by_name(language.file())?;
    ensure!(
        entry.compression() == zip::CompressionMethod::Stored,
        "Expected stored source"
    );
    entry.take(LIMIT + 1).read_to_string(&mut code)?;
    ensure!(
        archive(language, &code)? == bytes,
        "Noncanonical source package"
    );
    Ok((language, code))
}

fn build(package: &Path, expected: &str, go_only: bool, root: &Path) -> Result<PathBuf> {
    ensure!(
        crate::package::is_package(package),
        "Expected an .ewz input"
    );
    let (language, code) = read_code(&regular(package)?, expected)?;
    ensure!(
        !go_only || language == Language::Go,
        "Expected a Go source package"
    );
    fs::write(root.join(language.file()), code)?;
    if language == Language::Go {
        fs::write(root.join("go.mod"), "module ewz.local/app\n\ngo 1.21\n")?;
    }
    if language == Language::CSharp {
        // Only the launcher supplies MSBuild input. Require locally provisioned AOT packs.
        fs::write(
            root.join("app.csproj"),
            include_str!("../../sdk/conformance/Tally.csproj"),
        )?;
        fs::create_dir(root.join("empty-feed"))?;
    }
    let name = if cfg!(windows) { "app.exe" } else { "app" };
    let mut compiler = language.compiler(Path::new(name));
    let tool = compiler.get_program().to_string_lossy().into_owned();
    // A successful compiler can print banners (notably MSVC). Keep the
    // foreground program's two streams independent of the build tools.
    let mut diagnostics = tempfile::tempfile()?;
    let status = compiler
        .current_dir(root)
        .stdin(std::process::Stdio::null())
        .stdout(diagnostics.try_clone()?)
        .stderr(diagnostics.try_clone()?)
        .status()
        .with_context(|| {
            if language == Language::Go {
                "Install the native Go toolchain to compile this package".to_owned()
            } else {
                format!("Install the native {tool} toolchain to compile this package")
            }
        })?;
    if !status.success() {
        use std::io::Seek;
        diagnostics.rewind()?;
        std::io::copy(&mut diagnostics.take(64 * 1024), &mut std::io::stderr())?;
        anyhow::bail!("{tool} build failed ({status})");
    }
    let binary = if language == Language::CSharp {
        root.join("out").join(name)
    } else {
        root.join(name)
    };
    crate::package::check_compiler_output(&binary)?;
    Ok(binary)
}

pub(super) fn run(
    package: &Path,
    expected: &str,
    args: &[OsString],
) -> Result<std::process::ExitStatus> {
    let work = tempfile::tempdir()?;
    let binary = build(package, expected, false, work.path())?;
    // Only the child inherits the caller's standard input and working directory.
    Command::new(binary)
        .args(args)
        .status()
        .context("Start the reviewed native program")
}

pub(super) fn compile(package: &Path, expected: &str, output: &Path, go_only: bool) -> Result<()> {
    ensure!(!output.try_exists()?, "Choose a new output file");
    let work = tempfile::tempdir()?;
    let binary = build(package, expected, go_only, work.path())?;
    let parent = output
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    let tmp = tempfile::NamedTempFile::new_in(parent)?;
    fs::copy(&binary, tmp.path())?;
    wiz_base::save::persist_new(tmp.into_temp_path(), output)?;
    println!(
        "Built {} for {}. Inspect it before running.",
        output.display(),
        crate::package::host_target()?
    );
    Ok(())
}

pub(super) fn go_compiler() -> Command {
    let mut cmd = Command::new("go");
    cmd.envs([
        ("CGO_ENABLED", "0"),
        ("GOTOOLCHAIN", "local"),
        ("GOENV", "off"),
        ("GOWORK", "off"),
        ("GO111MODULE", "on"),
        ("GOPROXY", "off"),
        ("GOSUMDB", "off"),
        ("GOVCS", "*:off"),
        ("GOFLAGS", ""),
    ])
    .env_remove("GOOS")
    .env_remove("GOARCH")
    .args(["build", "-trimpath", "-buildvcs=false", "-o"]);
    cmd
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_reviewed_canonical_source_archive_can_build() {
        let bytes = archive(Language::Go, "package main\r\nfunc main() {}\r\n").unwrap();
        let digest = |data: &[u8]| hex::encode(Sha256::digest(data));
        let (language, code) = read_code(&bytes, &digest(&bytes)).unwrap();
        assert_eq!(language, Language::Go);
        assert_eq!(code, "package main\nfunc main() {}\n");
        assert!(read_code(&bytes, &"0".repeat(64)).is_err());
        let mut extra = bytes.clone();
        extra.extend_from_slice(b"trailing data");
        assert!(read_code(&extra, &digest(&extra)).is_err());
        let mut other = bytes;
        let pos = other
            .windows(language.manifest().len())
            .position(|w| w == language.manifest())
            .unwrap();
        other[pos] = b'x';
        assert!(read_code(&other, &digest(&other)).is_err());
        assert!(archive(language, " \n").is_err());
        assert!(archive(language, &"x".repeat(LIMIT as usize)).is_err());
    }
}
