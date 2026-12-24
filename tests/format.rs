use exewiz::{Recipe, Source, package, test_package::test_package};
use std::fs;
use std::io::{BufReader, Read, Write};
use std::path::Path;
use tempfile::tempdir;
use zip::{System, ZipArchive, ZipWriter, write::SimpleFileOptions};

fn website(root: &Path) -> Recipe {
    fs::create_dir_all(root.join("assets")).unwrap();
    fs::write(
        root.join("index.html"),
        b"<!doctype html><script src='assets/app.js'></script>",
    )
    .unwrap();
    fs::write(root.join("assets/app.js"), b"console.log('offline');").unwrap();
    Recipe {
        id: "org.example.game".into(),
        name: "Example Game".into(),
        version: "1.2.3".into(),
        mode: "run".into(),
        update: None,
        sources: vec![Source {
            target: "web".into(),
            root: root.into(),
            entry: "index.html".into(),
        }],
    }
}

fn rewrite(from: &Path, to: &Path, choose: &str, change: impl Fn(&mut Vec<u8>)) {
    let mut existing = ZipArchive::new(BufReader::new(fs::File::open(from).unwrap())).unwrap();
    let mut replacement = ZipWriter::new(fs::File::create(to).unwrap());
    for index in 0..existing.len() {
        let mut file = existing.by_index(index).unwrap();
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes).unwrap();
        let name = file.name().unwrap();
        if name == choose {
            change(&mut bytes);
        }
        let options = SimpleFileOptions::default()
            .system(System::Unix)
            .compression_method(file.compression())
            .unix_permissions(file.unix_mode().unwrap());
        replacement.start_file(name, options).unwrap();
        replacement.write_all(&bytes).unwrap();
    }
    replacement.finish().unwrap();
}

#[test]
fn signed_web_round_trip_and_deterministic_output() {
    let temporary = tempdir().unwrap();
    let input = temporary.path().join("input");
    let mut recipe = website(&input);
    recipe.update = Some("https://example.com/latest.ewiz".into());
    let first = temporary.path().join("game.ewiz");
    let second = temporary.path().join("game-copy.ewiz");
    let seed = [12; 32];
    let packed = package::pack(&recipe, &first, Some(&seed)).unwrap();
    assert!(packed.signer.is_some());
    let duplicate = package::pack(&recipe, &second, Some(&seed)).unwrap();
    assert_eq!(packed.digest, duplicate.digest);
    let read = package::inspect(&first).unwrap();
    assert_eq!(read.digest, packed.digest);
    assert_eq!(read.targets, ["web"]);
    assert_eq!(read.update, recipe.update);
    let destination = temporary.path().join("out");
    fs::create_dir(&destination).unwrap();
    let entry = package::extract(&first, &read.digest, "web", &destination).unwrap();
    assert_eq!(
        entry.path.canonicalize().unwrap(),
        destination.join("index.html").canonicalize().unwrap()
    );
    assert_eq!(
        fs::read(destination.join("assets/app.js")).unwrap(),
        b"console.log('offline');"
    );
    assert!(package::pack(&recipe, &first, Some(&seed)).is_err());
    assert!(package::extract(&first, &read.digest, "web", &destination).is_err());
}

#[test]
fn package_test_reports_portable_entry_and_uncompressed_size() {
    let temporary = tempdir().unwrap();
    let input = temporary.path().join("input");
    let mut recipe = website(&input);
    fs::create_dir(input.join("pages")).unwrap();
    let html = b"<!doctype html><script src='../assets/app.js'></script>";
    fs::remove_file(input.join("index.html")).unwrap();
    fs::write(input.join("pages/Play Game.html"), html).unwrap();
    fs::write(input.join("assets/empty.txt"), []).unwrap();
    recipe.sources[0].entry = "pages/Play Game.html".into();
    recipe.update = Some("https://example.invalid/latest.ewiz".into());
    let path = temporary.path().join("game.ewiz");
    let info = package::pack(&recipe, &path, Some(&[15; 32])).unwrap();
    let report = test_package(&path).unwrap();

    assert_eq!(report.info, info);
    assert_eq!(report.results.len(), 1);
    let test = &report.results[0];
    assert_eq!(test.target, "web");
    assert_eq!(test.entry, "pages/Play Game.html");
    assert_eq!(test.files, 3);
    assert_eq!(
        test.bytes,
        (html.len() + b"console.log('offline');".len()) as u64
    );

    let result_json = serde_json::to_value(report).unwrap();
    assert_eq!(result_json["results"][0]["entry"], "pages/Play Game.html");
    assert_eq!(result_json["info"]["digest"], info.digest);
}

#[test]
fn wrong_digest_signature_and_content_are_rejected() {
    let temporary = tempdir().unwrap();
    let recipe = website(&temporary.path().join("input"));
    let first = temporary.path().join("game.ewiz");
    let packed = package::pack(&recipe, &first, Some(&[13; 32])).unwrap();
    let out = temporary.path().join("out");
    assert!(package::extract(&first, &"00".repeat(32), "web", &out).is_err());
    assert!(!out.exists());
    assert!(package::extract(&first, &packed.digest, "windows-x64", &out).is_err());
    assert!(!out.exists());

    let changed = temporary.path().join("changed.ewiz");
    rewrite(&first, &changed, "manifest.json", |bytes| {
        let index = bytes
            .windows(b"1.2.3".len())
            .position(|slice| slice == b"1.2.3")
            .unwrap();
        bytes[index + 4] = b'4';
    });
    let error = package::inspect(&changed).unwrap_err();
    assert!(
        format!("{error:#}").contains("signature verification failed"),
        "{error:#}"
    );

    let changed = temporary.path().join("payload-changed.ewiz");
    rewrite(&first, &changed, "payload/web/assets/app.js", |bytes| {
        bytes[5] ^= 1
    });
    let error = package::inspect(&changed).unwrap_err();
    assert!(
        format!("{error:#}").contains("digest mismatch"),
        "{error:#}"
    );
    let error = format!("{:#}", test_package(&changed).unwrap_err());
    assert!(
        error.contains("Verify package") && error.contains("digest mismatch"),
        "{error}"
    );
}

#[test]
fn unexpected_archive_members_leaves_extraction_destination_untouched() {
    let temporary = tempdir().unwrap();
    let recipe = website(&temporary.path().join("input"));
    let first = temporary.path().join("game.ewiz");
    package::pack(&recipe, &first, None).unwrap();
    let file = fs::OpenOptions::new()
        .read(true)
        .write(true)
        .open(&first)
        .unwrap();
    let mut zip = ZipWriter::new_append(file).unwrap();
    zip.start_file(
        "unexpected.txt",
        SimpleFileOptions::default().system(System::Unix),
    )
    .unwrap();
    zip.write_all(b"unexpected archive data").unwrap();
    zip.finish().unwrap();
    let bytes = fs::read(&first).unwrap();
    use sha2::{Digest, Sha256};
    let digest = hex::encode(Sha256::digest(&bytes));
    let destination = temporary.path().join("destination");
    fs::create_dir(&destination).unwrap();
    let error = package::extract(&first, &digest, "web", &destination).unwrap_err();
    assert!(
        format!("{error:#}").contains("members do not match"),
        "{error:#}"
    );
    assert!(destination.read_dir().unwrap().next().is_none());
}

#[test]
fn packaging_rejects_bad_paths_credentials_and_signing_seeds() {
    let temporary = tempdir().unwrap();
    let input = temporary.path().join("input");
    let mut recipe = website(&input);
    recipe.sources[0].entry = "../outside.html".into();
    assert!(package::check(&recipe).is_err());
    recipe.sources[0].entry = "index.html".into();
    recipe.update = Some("https://someone:password@example.com/latest.ewiz".into());
    assert!(package::check(&recipe).is_err());
    recipe.update = Some("https://example.com/latest.ewiz".into());
    assert!(package::pack(&recipe, &temporary.path().join("out.ewiz"), None).is_err());
    recipe.update = None;
    // Every one of these can add or reorder lines in the first-run question.
    for text in [
        "\n",
        "\u{1b}",
        "\u{200f}",
        "\u{2028}",
        "\u{2029}",
        "\u{202e}",
        "\u{2066}",
        "  ",
        " \u{2800}",
    ] {
        recipe.name = format!("Game{text}Verified publisher");
        assert!(package::check(&recipe).is_err(), "{text:?}");
        recipe.name = "Game".into();
        recipe.update = Some(format!("https://example.com/{text}Verified/latest.ewiz"));
        assert!(package::check(&recipe).is_err(), "{text:?}");
        recipe.update = None;
    }
    recipe.name = "The Game 2".into();
    package::check(&recipe).unwrap();
    recipe.name = "Game".into();
    fs::write(input.join("publisher.ewiz-key"), [7; 32]).unwrap();
    assert!(package::check(&recipe).is_err());
    fs::remove_file(input.join("publisher.ewiz-key")).unwrap();
    fs::write(input.join("accidental.txt"), [7; 32]).unwrap();
    assert!(package::pack(&recipe, &temporary.path().join("out.ewiz"), Some(&[7; 32])).is_err());
    assert!(!temporary.path().join("out.ewiz").exists());
}

// A case-insensitive volume cannot create "assets" and "ASSETS" side by side.
// Exercise the archive validator on every host before testing the real filesystem.
#[test]
fn conflicting_directory_case_is_rejected_on_every_host() {
    let temporary = tempdir().unwrap();
    let input = temporary.path().join("input");
    let recipe = website(&input);
    let good = temporary.path().join("original.ewz");
    let conflict = temporary.path().join("conflict.ewz");
    package::pack(&recipe, &good, None).unwrap();
    rewrite(&good, &conflict, "manifest.json", |bytes| {
        let mut manifest: serde_json::Value = serde_json::from_slice(bytes).unwrap();
        let files = manifest["builds"][0]["files"].as_array_mut().unwrap();
        let mut other = files[0].clone();
        other["path"] = "ASSETS/Other.js".into();
        files.insert(0, other);
        *bytes = serde_json::to_vec(&manifest).unwrap();
    });
    let error = package::inspect(&conflict).unwrap_err();
    assert!(
        format!("{error:#}").contains("case-insensitive"),
        "{error:#}"
    );

    if !input.join("ASSETS").try_exists().unwrap() {
        fs::create_dir(input.join("ASSETS")).unwrap();
        fs::write(input.join("ASSETS/Other.js"), b"one").unwrap();
        let error = package::check(&recipe).unwrap_err();
        assert!(
            format!("{error:#}").contains("case-insensitive"),
            "{error:#}"
        );
    }
}

#[cfg(unix)]
#[test]
fn symlinks_are_rejected() {
    let temporary = tempdir().unwrap();
    let input = temporary.path().join("input");
    let recipe = website(&input);
    std::os::unix::fs::symlink(temporary.path(), input.join("outside")).unwrap();
    assert!(package::check(&recipe).is_err());
}

fn pe(machine: u16) -> Vec<u8> {
    let mut bytes = vec![0; 256];
    bytes[..2].copy_from_slice(b"MZ");
    bytes[60..64].copy_from_slice(&64u32.to_le_bytes());
    bytes[64..68].copy_from_slice(b"PE\0\0");
    bytes[68..70].copy_from_slice(&machine.to_le_bytes());
    bytes[70..72].copy_from_slice(&1u16.to_le_bytes());
    bytes[84..86].copy_from_slice(&112u16.to_le_bytes());
    bytes[86..88].copy_from_slice(&2u16.to_le_bytes());
    bytes[88..90].copy_from_slice(&0x020bu16.to_le_bytes());
    bytes[104..108].copy_from_slice(&0x1000u32.to_le_bytes());
    bytes[156..158].copy_from_slice(&3u16.to_le_bytes());
    bytes
}

fn elf(machine: u16) -> Vec<u8> {
    let mut bytes = vec![0; 120];
    bytes[..7].copy_from_slice(b"\x7fELF\x02\x01\x01");
    bytes[16..18].copy_from_slice(&3u16.to_le_bytes());
    bytes[18..20].copy_from_slice(&machine.to_le_bytes());
    bytes[24..32].copy_from_slice(&0x1000u64.to_le_bytes());
    bytes[32..40].copy_from_slice(&64u64.to_le_bytes());
    bytes[54..56].copy_from_slice(&56u16.to_le_bytes());
    bytes[56..58].copy_from_slice(&1u16.to_le_bytes());
    bytes
}

fn mach(cpu: u32) -> Vec<u8> {
    let mut bytes = vec![0; 40];
    bytes[..4].copy_from_slice(b"\xcf\xfa\xed\xfe");
    bytes[4..8].copy_from_slice(&cpu.to_le_bytes());
    bytes[12..16].copy_from_slice(&2u32.to_le_bytes());
    bytes[16..20].copy_from_slice(&1u32.to_le_bytes());
    bytes[20..24].copy_from_slice(&8u32.to_le_bytes());
    bytes
}

fn universal() -> Vec<u8> {
    let mut bytes = vec![0; 256];
    bytes[..4].copy_from_slice(b"\xca\xfe\xba\xbe");
    bytes[4..8].copy_from_slice(&2u32.to_be_bytes());
    for (index, (cpu, offset)) in [(0x01000007u32, 96u32), (0x0100000c, 160)]
        .into_iter()
        .enumerate()
    {
        let header = 8 + index * 20;
        bytes[header..header + 4].copy_from_slice(&cpu.to_be_bytes());
        bytes[header + 8..header + 12].copy_from_slice(&offset.to_be_bytes());
        bytes[header + 12..header + 16].copy_from_slice(&40u32.to_be_bytes());
        bytes[offset as usize..offset as usize + 40].copy_from_slice(&mach(cpu));
    }
    bytes
}

#[test]
fn limited_native_packages_are_explicit_and_never_relax_legacy_coverage() {
    let temp = tempdir().unwrap();
    let root = temp.path();
    let mut recipe = website(&root.join("web"));
    let output = root.join("game.ewz");
    let limited = |r: &Recipe| package::pack_for_platforms(r, &output, None, false, true);
    assert!(limited(&recipe).is_err());
    recipe.sources.clear();
    assert!(limited(&recipe).is_err());
    let windows = root.join("win");
    fs::create_dir(&windows).unwrap();
    fs::write(windows.join("game.exe"), pe(0x8664)).unwrap();
    let source = Source {
        target: "windows-x64".into(),
        root: windows,
        entry: "game.exe".into(),
    };
    recipe.sources.push(source.clone());
    assert!(package::pack(&recipe, &output, None).is_err());
    recipe.sources.push(source);
    assert!(limited(&recipe).is_err());
    recipe.sources.pop();
    recipe.sources[0].target = "windows-arm64".into();
    assert!(limited(&recipe).is_err());
    recipe.sources[0].target = "windows-x64".into();
    let (info, _) = limited(&recipe).unwrap();
    assert_eq!(info.format, "exewiz-4");
    assert_eq!(info.minimum_launcher(), "0.5.0");
    assert_eq!(info.targets, ["windows-x64"]);
    assert_eq!(test_package(&output).unwrap().results.len(), 1);
    let report = exewiz::doctor::inspect(&output).unwrap();
    assert!(report.passed());
    assert!(report.to_string().contains("unsupported"));
    assert_eq!(
        exewiz::target(&info).is_ok(),
        cfg!(all(target_os = "windows", target_arch = "x86_64"))
    );
    let legacy = root.join("legacy.ewz");
    rewrite(&output, &legacy, "manifest.json", |bytes| {
        *bytes = String::from_utf8(bytes.clone())
            .unwrap()
            .replace("exewiz-4", "exewiz-3")
            .into_bytes();
    });
    assert!(package::inspect(&legacy).is_err());
    let signed = root.join("signed.ewz");
    let (info, _) =
        package::pack_for_platforms(&recipe, &signed, Some(&[27; 32]), true, true).unwrap();
    assert!(info.signer.is_some());
    assert_eq!(package::inspect(&signed).unwrap(), info);
}

#[test]
fn native_coverage_and_real_header_fields_checked_for_all_targets() {
    let temporary = tempdir().unwrap();
    let root = temporary.path();
    let mut recipe = website(&root.join("web"));
    recipe.sources.clear();
    let mac = root.join("mac");
    fs::create_dir_all(mac.join("Game.app/Contents/MacOS")).unwrap();
    let plist = plist::Value::Dictionary(
        [(
            "CFBundleExecutable".to_owned(),
            plist::Value::String("Native Game".into()),
        )]
        .into_iter()
        .collect(),
    );
    plist
        .to_file_binary(mac.join("Game.app/Contents/Info.plist"))
        .unwrap();
    fs::write(mac.join("Game.app/Contents/MacOS/Native Game"), universal()).unwrap();
    for (target, filename, data) in [
        ("windows-x64", "game.exe", pe(0x8664)),
        ("windows-arm64", "game.exe", pe(0xaa64)),
        ("linux-x64", "game", elf(62)),
        ("linux-arm64", "game", elf(183)),
    ] {
        let root = root.join(target);
        fs::create_dir(&root).unwrap();
        fs::write(root.join(filename), data).unwrap();
        recipe.sources.push(Source {
            target: target.into(),
            root,
            entry: filename.into(),
        });
    }
    recipe.sources.push(Source {
        target: "macos-x64".into(),
        root: mac.clone(),
        entry: "Game.app".into(),
    });
    let errors = format!("{:#}", package::check(&recipe).unwrap_err());
    assert!(errors.contains("Missing macos-arm64"));
    recipe.sources.push(Source {
        target: "macos-arm64".into(),
        root: mac,
        entry: "Game.app".into(),
    });
    let expected = [
        "linux-arm64",
        "linux-x64",
        "macos-arm64",
        "macos-x64",
        "windows-arm64",
        "windows-x64",
    ];
    assert_eq!(package::check(&recipe).unwrap(), expected);
    let mut incomplete = recipe.clone();
    incomplete
        .sources
        .retain(|s| s.target != "windows-arm64" && s.target != "linux-arm64");
    let failure = format!("{:#}", package::check(&incomplete).unwrap_err());
    assert!(failure.contains("Missing linux-arm64") && failure.contains("Missing windows-arm64"));
    let incomplete_path = root.join("incomplete.ewiz");
    assert!(package::pack(&incomplete, &incomplete_path, None).is_err());
    assert!(!incomplete_path.exists());
    // Repeat across targets and across the 32 KiB Deflate window. The same
    // bytes use different logical names in a few targets.
    let mut random = 0xc3bb_463d_812b_4757_u64;
    let asset = (0..48_000)
        .map(|_| {
            random ^= random << 13;
            random ^= random >> 7;
            random ^= random << 17;
            (random >> 29) as u8
        })
        .collect::<Vec<_>>()
        .repeat(8);
    for source in &recipe.sources {
        fs::write(source.root.join(shared_asset(&source.target)), &asset).unwrap();
    }
    let package_path = root.join("native.ewiz");
    let (info, standard_size) =
        package::pack_with_compression(&recipe, &package_path, None, true).unwrap();
    assert_eq!(info.format, "exewiz-3");
    assert!(fs::metadata(&package_path).unwrap().len() < standard_size);
    assert_eq!(info.targets, expected);
    let mut zip = ZipArchive::new(BufReader::new(fs::File::open(&package_path).unwrap())).unwrap();
    assert_eq!(zip.len(), 8);
    let mut manifest = String::new();
    zip.by_name("manifest.json")
        .unwrap()
        .read_to_string(&mut manifest)
        .unwrap();
    let manifest: serde_json::Value = serde_json::from_str(&manifest).unwrap();
    let mut digests = std::collections::BTreeSet::new();
    for build in manifest["builds"].as_array().unwrap() {
        let expected_name = shared_asset(build["target"].as_str().unwrap());
        let record = build["files"]
            .as_array()
            .unwrap()
            .iter()
            .find(|record| record["path"] == expected_name)
            .unwrap();
        assert_eq!(record["storage"], "shared");
        assert_eq!(record["codec"], "zstd");
        digests.insert(record["sha256"].as_str().unwrap());
    }
    assert_eq!(digests.len(), 1);
    drop(zip);
    let report = test_package(&package_path).unwrap();
    let staged = report
        .results
        .iter()
        .map(|result| result.target.as_str())
        .collect::<Vec<_>>();
    assert_eq!(staged, expected);
    for result in report.results {
        let (entry, files) = match result.target.as_str() {
            "macos-arm64" | "macos-x64" => ("Game.app", 3),
            "linux-arm64" | "linux-x64" => ("game", 2),
            _ => ("game.exe", 2),
        };
        assert_eq!(result.entry, entry);
        assert_eq!(result.files, files);
        assert!(result.bytes > 0);
    }
    for target in expected {
        let output = root.join(format!("out-{target}"));
        let entry = package::extract(&package_path, &info.digest, target, &output).unwrap();
        assert_eq!(entry.target, target);
        assert!(entry.path.exists());
        assert_eq!(fs::read(output.join(shared_asset(target))).unwrap(), asset);
        #[cfg(unix)]
        if target.starts_with("linux-") {
            use std::os::unix::fs::PermissionsExt;
            assert_eq!(
                fs::metadata(entry.path).unwrap().permissions().mode() & 0o777,
                0o755
            );
        }
    }
    let changed = root.join("wrong-alias.ewz");
    rewrite(&package_path, &changed, "manifest.json", |bytes| {
        let mut manifest: serde_json::Value = serde_json::from_slice(bytes).unwrap();
        let record = manifest["builds"][0]["files"]
            .as_array_mut()
            .unwrap()
            .iter_mut()
            .find(|record| record["path"] == "assets-linux.bin")
            .unwrap();
        record["size"] = (asset.len() as u64 + 1).into();
        *bytes = serde_json::to_vec(&manifest).unwrap();
    });
    let error = format!("{:#}", package::inspect(&changed).unwrap_err());
    assert!(
        error.contains("Inconsistent shared payload aliases"),
        "{error}"
    );

    fs::write(root.join("windows-x64/game.exe"), pe(0xaa64)).unwrap();
    fs::write(root.join("linux-x64/game"), elf(183)).unwrap();
    let errors = format!("{:#}", package::check(&recipe).unwrap_err());
    assert!(errors.contains("windows-x64: PE architecture"), "{errors}");
    assert!(errors.contains("linux-x64: ELF architecture"), "{errors}");
}

fn shared_asset(target: &str) -> &'static str {
    if target.starts_with("linux-") {
        "assets-linux.bin"
    } else {
        "assets.bin"
    }
}
