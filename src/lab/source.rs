//! Compile-only developer experiment. Never called by the file handler or runner.
use super::*;
use std::io::Read;

const LIMIT: u64 = 256 * 1024;
const MANIFEST: &[u8] =
    br#"{"format":"ewz-go-lab-1","entry":"main.go","language":"go","dependencies":"stdlib"}"#;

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

fn archive(code: &str) -> Result<Vec<u8>> {
    ensure!(
        !code.trim().is_empty() && !code.contains('\0'),
        "Expected Go source"
    );
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let options = SimpleFileOptions::default()
        .system(zip::System::Unix)
        .compression_method(zip::CompressionMethod::Stored)
        .last_modified_time(zip::DateTime::default());
    zip.start_file("manifest.json", options)?;
    zip.write_all(MANIFEST)?;
    zip.start_file("main.go", options)?;
    zip.write_all(code.replace("\r\n", "\n").as_bytes())?;
    let data = zip.finish()?.into_inner();
    ensure!(data.len() as u64 <= LIMIT, "Lab archive exceeds 256 KiB");
    Ok(data)
}

pub(super) fn pack(source: &Path, output: &Path) -> Result<()> {
    ensure!(
        crate::package::is_package(output),
        "Expected an .ewz output"
    );
    let bytes = archive(std::str::from_utf8(&regular(source)?)?)?;
    fs::File::create_new(output)?.write_all(&bytes)?;
    println!(
        "{}  {}",
        hex::encode(Sha256::digest(&bytes)),
        output.display()
    );
    Ok(())
}

fn read_code(bytes: &[u8], expected: &str) -> Result<String> {
    ensure!(
        hex::encode(Sha256::digest(bytes)) == expected,
        "Review the package digest before building"
    );
    let mut zip = ZipArchive::new(Cursor::new(bytes))?;
    ensure!(zip.len() == 2, "Expected only manifest.json and main.go");
    let mut code = String::new();
    let entry = zip.by_name("main.go")?;
    ensure!(
        entry.compression() == zip::CompressionMethod::Stored,
        "Expected stored source"
    );
    entry.take(LIMIT + 1).read_to_string(&mut code)?;
    ensure!(archive(&code)? == bytes, "Noncanonical source package");
    Ok(code)
}

pub(super) fn compile(package: &Path, expected: &str, output: &Path) -> Result<()> {
    ensure!(
        crate::package::is_package(package),
        "Expected an .ewz input"
    );
    let code = read_code(&regular(package)?, expected)?;
    ensure!(!output.try_exists()?, "Choose a new output file");
    let work = tempfile::tempdir()?;
    fs::write(work.path().join("main.go"), code)?;
    fs::write(
        work.path().join("go.mod"),
        "module ewz.local/app\n\ngo 1.21\n",
    )?;
    let name = if cfg!(windows) { "app.exe" } else { "app" };
    let status = go_compiler()
        .args([name, "main.go"])
        .current_dir(work.path())
        .status()
        .context("Install the native Go toolchain to compile this package")?;
    ensure!(status.success(), "Go build failed ({status})");
    let binary = work.path().join(name);
    crate::package::check_compiler_output(&binary)?;
    let parent = output
        .parent()
        .filter(|p| !p.as_os_str().is_empty())
        .unwrap_or(Path::new("."));
    let tmp = tempfile::NamedTempFile::new_in(parent)?;
    fs::copy(&binary, tmp.path())?;
    tmp.persist_noclobber(output)?;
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
        let bytes = archive("package main\r\nfunc main() {}\r\n").unwrap();
        let digest = |data: &[u8]| hex::encode(Sha256::digest(data));
        let code = read_code(&bytes, &digest(&bytes)).unwrap();
        assert_eq!(code, "package main\nfunc main() {}\n");
        assert!(read_code(&bytes, &"0".repeat(64)).is_err());
        let mut extra = bytes.clone();
        extra.extend_from_slice(b"trailing data");
        assert!(read_code(&extra, &digest(&extra)).is_err());
        let mut other = bytes;
        let pos = other
            .windows(MANIFEST.len())
            .position(|w| w == MANIFEST)
            .unwrap();
        other[pos] = b'x';
        assert!(read_code(&other, &digest(&other)).is_err());
        assert!(archive(" \n").is_err());
        assert!(archive(&"x".repeat(LIMIT as usize)).is_err());
    }
}
