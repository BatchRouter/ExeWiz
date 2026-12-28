//! Package ordinary source trees. Only the operator's separate recipe selects commands.
use super::*;
use crate::package;
use anyhow::bail;
use std::process::ExitStatus;

const LIMIT: usize = 16 * 1024 * 1024;
const MAX_ENTRIES: usize = 1024;
type Files = BTreeMap<String, Vec<u8>>;

#[derive(serde::Deserialize)]
#[serde(deny_unknown_fields)]
struct Recipe {
    build: Vec<Vec<String>>,
    run: Vec<String>,
    // Only the operator's separate recipe can select an existing executable.
    installed_sha256: Option<String>,
}

fn read_limited(file: impl Read, budget: usize) -> Result<Vec<u8>> {
    let mut bytes = vec![];
    file.take(budget as u64 + 1).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= budget, "Project size limit exceeded");
    Ok(bytes)
}

fn payload(name: &str, data: &[u8]) -> Result<()> {
    package::portable_path(name)?;
    for part in name.split('/') {
        let lower = part.to_ascii_lowercase();
        ensure!(
            !matches!(
                lower.as_str(),
                "build"
                    | "target"
                    | "node_modules"
                    | ".git"
                    | ".env"
                    | ".venv"
                    | "__pycache__"
                    | "bin"
                    | "obj"
                    | ".gradle"
                    | ".cxx"
                    | "local.properties"
                    | "key.properties"
                    | "xcuserdata"
                    | "deriveddata"
            ) && !lower.starts_with(".env.")
                && ![".jks", ".keystore", ".p12", ".pem", ".mobileprovision"]
                    .iter()
                    .any(|suffix| lower.ends_with(suffix)),
            "Choose a clean source tree without {part}"
        );
    }
    let png = name.ends_with(".png") && data.starts_with(b"\x89PNG\r\n\x1a\n");
    ensure!(
        png || (!data.contains(&0) && std::str::from_utf8(data).is_ok()),
        "Project lab supports UTF-8 source and PNG assets only: {name}"
    );
    Ok(())
}

fn archive(files: &Files) -> Result<Vec<u8>> {
    ensure!(
        !files.is_empty() && files.len() <= MAX_ENTRIES,
        "Expected 1 to 1024 source files"
    );
    package::validate_paths(files.keys().map(String::as_str))?;
    let mut zip = ZipWriter::new(Cursor::new(Vec::new()));
    let opt = SimpleFileOptions::default()
        .system(zip::System::Unix)
        .compression_method(zip::CompressionMethod::Stored)
        .last_modified_time(zip::DateTime::default());
    let mut hashes = BTreeMap::new();
    for (name, data) in files {
        payload(name, data)?;
        hashes.insert(name, hex::encode(Sha256::digest(data)));
        zip.start_file(format!("project/{name}"), opt)?;
        zip.write_all(data)?;
    }
    zip.start_file("manifest.json", opt)?;
    serde_json::to_writer(
        &mut zip,
        &serde_json::json!({"format":"ewz-project-lab-1","files":hashes}),
    )?;
    let bytes = zip.finish()?.into_inner();
    ensure!(bytes.len() <= LIMIT, "Project archive exceeds 16 MiB");
    Ok(bytes)
}

pub(super) fn pack(directory: &Path, output: &Path) -> Result<()> {
    ensure!(package::is_package(output), "Expected an .ewz output");
    let mut files = Files::new();
    let mut remaining = LIMIT;
    for (name, path) in package::project_files(directory)? {
        ensure!(files.len() < MAX_ENTRIES, "Too many source files");
        let bytes = read_limited(package::open_regular(&path)?, remaining)?;
        remaining -= bytes.len();
        files.insert(name, bytes);
    }
    let bytes = archive(&files)?;
    fs::File::create_new(output)?.write_all(&bytes)?;
    println!(
        "{}  {}",
        hex::encode(Sha256::digest(&bytes)),
        output.display()
    );
    Ok(())
}

fn unpack(bytes: &[u8], expected: &str) -> Result<Files> {
    ensure!(
        hex::encode(Sha256::digest(bytes)) == expected,
        "Review the project digest before building"
    );
    let mut zip = ZipArchive::new(Cursor::new(bytes))?;
    ensure!(
        (2..=MAX_ENTRIES + 1).contains(&zip.len()),
        "Unexpected project file count"
    );
    let mut files = Files::new();
    let mut budget = LIMIT;
    for index in 0..zip.len() - 1 {
        let item = zip.by_index(index)?;
        ensure!(
            item.compression() == zip::CompressionMethod::Stored,
            "Unexpected compression"
        );
        let full = item.name()?;
        let name = full
            .strip_prefix("project/")
            .context("Expected a project member")?
            .to_owned();
        let data = read_limited(item, budget)?;
        budget -= data.len();
        ensure!(files.insert(name, data).is_none(), "Duplicate project file");
    }
    // A round trip also checks member order, metadata, all file hashes and the manifest.
    ensure!(
        archive(&files)? == bytes,
        "Project manifest or archive differs from reviewed sources"
    );
    Ok(files)
}

pub(super) fn run(
    path: &Path,
    expected: &str,
    recipe: &Path,
    args: &[OsString],
) -> Result<ExitStatus> {
    ensure!(package::is_package(path), "Expected an .ewz project");
    let bytes = read_limited(package::open_regular(path)?, LIMIT)?;
    let files = unpack(&bytes, expected)?;
    let commands: Recipe =
        serde_json::from_slice(&read_limited(package::open_regular(recipe)?, 65536)?)?;
    for argv in commands.build.iter().chain([&commands.run]) {
        ensure!(
            argv.first().is_some_and(|s| !s.trim().is_empty()),
            "Expected a command in the local recipe"
        );
    }
    if let Some(pin) = commands.installed_sha256 {
        let path = Path::new(&commands.run[0]);
        ensure!(
            commands.build.is_empty() && path.is_absolute(),
            "Installed applications require an absolute executable and no build steps"
        );
        let mut hash = Sha256::new();
        std::io::copy(&mut package::open_regular(path)?, &mut hash)?;
        ensure!(
            hex::encode(hash.finalize()) == pin,
            "Installed executable differs from the reviewed build"
        );
        // Assets live beside the installed executable. Keep the caller's working
        // directory and streams, and leave no extracted sources on interruption.
        let mut app = Command::new(path);
        app.args(&commands.run[1..]).args(args);
        #[cfg(unix)]
        {
            use std::os::unix::process::CommandExt;
            return Err(app.exec()).context("Launch the installed application");
        }
        #[cfg(not(unix))]
        return app.status().context("Launch the installed application");
    }
    let dir = tempfile::Builder::new().prefix("project test ").tempdir()?;
    for (name, data) in files {
        let path = dir.path().join(name);
        fs::create_dir_all(path.parent().context("Missing parent")?)?;
        fs::File::create_new(path)?.write_all(&data)?;
    }
    let command = |argv: &[String]| {
        let tool = Path::new(&argv[0]);
        let mut cmd = if tool.is_relative() && tool.components().count() > 1 {
            Command::new(dir.path().join(tool))
        } else {
            Command::new(tool)
        };
        cmd.args(&argv[1..]).current_dir(dir.path());
        cmd
    };
    for build in commands.build {
        let status = command(&build)
            .stdout(std::process::Stdio::from(std::io::stderr()))
            .status()
            .with_context(|| format!("Start local build tool {}", build[0]))?;
        if !status.success() {
            bail!("{} build failed ({status})", build[0])
        }
    }
    command(&commands.run)
        .args(args)
        .status()
        .context("Launch the freshly built application")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn canonical_source_tree_must_match_its_manifest() {
        let files = Files::from([
            ("src/main.rs".into(), b"fn main() {}".to_vec()),
            ("assets/settings.txt".into(), b"999\n".to_vec()),
        ]);
        let bytes = archive(&files).unwrap();
        let hash = |data: &[u8]| hex::encode(Sha256::digest(data));
        assert_eq!(unpack(&bytes, &hash(&bytes)).unwrap(), files);
        assert!(unpack(&bytes, "wrong").is_err());
        let mut corrupt = bytes;
        let pos = corrupt.windows(3).position(|v| v == b"999").unwrap();
        corrupt[pos] = b'8';
        assert!(unpack(&corrupt, &hash(&corrupt)).is_err());
        for name in [
            "../escape",
            "a/b/../../../other",
            ".env",
            "node_modules/app.js",
            "src/CON",
            "obj/app.o",
            "android/local.properties",
            "android/upload.JKS",
            "ios/developer.p12",
            "app.xcodeproj/xcuserdata/name/file",
        ] {
            assert!(archive(&Files::from([(name.into(), vec![65])])).is_err());
        }
        assert!(archive(&Files::from([("x".into(), vec![0, 255])])).is_err());
        assert!(
            archive(&Files::from([
                ("x".into(), vec![65]),
                ("X".into(), vec![65])
            ]))
            .is_err()
        );
    }
}
