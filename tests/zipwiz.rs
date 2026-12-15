use exewiz::{Recipe, Source, package, test_package::test_package};
use serde_json::Value;
use std::fs::{self, File};
use std::io::{BufReader, Cursor, Read, Write};
use std::path::Path;
use tempfile::tempdir;
use zip::{CompressionMethod, System, ZipArchive, ZipWriter, write::SimpleFileOptions};

fn website(directory: &Path) -> Recipe {
    fs::create_dir(directory).unwrap();
    fs::write(
        directory.join("index.html"),
        b"<!doctype html><title>Codec test</title>",
    )
    .unwrap();
    Recipe {
        id: "org.example.codec".to_owned(),
        name: "Codec Test".to_owned(),
        version: "1.0.0".to_owned(),
        mode: "run".to_owned(),
        update: None,
        sources: vec![Source {
            target: "web".to_owned(),
            root: directory.to_owned(),
            entry: "index.html".to_owned(),
        }],
    }
}

fn noise(size: usize) -> Vec<u8> {
    let mut state = 0xc3bb_463d_812b_4757_u64;
    (0..size)
        .map(|_| {
            state ^= state << 13;
            state ^= state >> 7;
            state ^= state << 17;
            (state >> 29) as u8
        })
        .collect()
}

fn package_entry(path: &Path, name: &str) -> (CompressionMethod, Vec<u8>) {
    let mut archive = ZipArchive::new(BufReader::new(File::open(path).unwrap())).unwrap();
    let mut file = archive.by_name(name).unwrap();
    let mut bytes = Vec::new();
    file.read_to_end(&mut bytes).unwrap();
    (file.compression(), bytes)
}

fn rewrite(
    path: &Path,
    output: &Path,
    change: impl Fn(&str, &mut Vec<u8>, &mut CompressionMethod),
) {
    let mut previous = ZipArchive::new(BufReader::new(File::open(path).unwrap())).unwrap();
    let mut next = ZipWriter::new(File::create(output).unwrap());
    for i in 0..previous.len() {
        let mut file = previous.by_index(i).unwrap();
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes).unwrap();
        let name = file.name().unwrap();
        let mut method = file.compression();
        change(&name, &mut bytes, &mut method);
        let options = SimpleFileOptions::default()
            .system(System::Unix)
            .compression_method(method)
            .unix_permissions(file.unix_mode().unwrap());
        next.start_file(name, options).unwrap();
        next.write_all(&bytes).unwrap();
    }
    next.finish().unwrap();
}

#[test]
fn standard_package_is_byte_identical_to_the_legacy_orbit_release() {
    let temp = tempdir().unwrap();
    let source = temp.path().join("orbit");
    fs::create_dir(&source).unwrap();
    fs::write(
        source.join("index.html"),
        include_bytes!("../examples/Orbit/index.html"),
    )
    .unwrap();
    let mut recipe: Recipe = serde_json::from_str(include_str!("../examples/orbit.json")).unwrap();
    recipe.sources[0].root = source;
    let path = temp.path().join("orbit.ewz");
    let info = package::pack(&recipe, &path, None).unwrap();
    assert_eq!(
        info.digest,
        "3661d40799de446de629052a6dfddcab95f4c93de8729f770856e67b1554c5b9"
    );
}

#[test]
fn zipwiz_falls_back_to_the_exact_standard_package_when_no_member_wins() {
    let temp = tempdir().unwrap();
    let recipe = website(&temp.path().join("website"));
    fs::write(recipe.sources[0].root.join("noise.bin"), noise(80_000)).unwrap();
    let standard = temp.path().join("standard.ewz");
    let candidate = temp.path().join("candidate.ewz");
    package::pack(&recipe, &standard, None).unwrap();
    let (_, legacy_size) = package::pack_with_compression(&recipe, &candidate, None, true).unwrap();
    assert_eq!(legacy_size, fs::metadata(&standard).unwrap().len());
    assert_eq!(fs::read(&standard).unwrap(), fs::read(&candidate).unwrap());
    let (_, manifest) = package_entry(&candidate, "manifest.json");
    let manifest: Value = serde_json::from_slice(&manifest).unwrap();
    assert_eq!(manifest["format"], "exewiz-1");
    assert!(
        manifest["builds"][0]["files"]
            .as_array()
            .unwrap()
            .iter()
            .all(|record| record.get("codec").is_none())
    );
}

#[test]
fn signed_zipwiz_payload_round_trips_and_protects_the_codec_metadata() {
    let temp = tempdir().unwrap();
    let mut recipe = website(&temp.path().join("website"));
    recipe.update = Some("https://example.invalid/latest.ewz".to_owned());
    let asset = noise(48_000).repeat(8);
    fs::write(recipe.sources[0].root.join("game.bin"), &asset).unwrap();
    let package_path = temp.path().join("game.ewz");
    let (info, legacy_size) =
        package::pack_with_compression(&recipe, &package_path, Some(&[47; 32]), true).unwrap();
    assert!(fs::metadata(&package_path).unwrap().len() < legacy_size);
    assert_eq!(package::inspect(&package_path).unwrap(), info);
    assert!(info.signer.is_some());
    let (method, bytes) = package_entry(&package_path, "payload/web/game.bin");
    assert_eq!(method, CompressionMethod::Stored);
    assert!(bytes.starts_with(b"\x28\xb5\x2f\xfd"));
    assert_eq!(zstd::stream::decode_all(Cursor::new(bytes)).unwrap(), asset);
    let (_, manifest) = package_entry(&package_path, "manifest.json");
    let manifest: Value = serde_json::from_slice(&manifest).unwrap();
    assert_eq!(manifest["format"], "exewiz-2");
    let files = manifest["builds"][0]["files"].as_array().unwrap();
    assert!(
        files
            .iter()
            .any(|file| file["path"] == "game.bin" && file["codec"] == "zstd")
    );
    assert!(
        files
            .iter()
            .any(|file| file["path"] == "index.html" && file.get("codec").is_none())
    );

    let output = temp.path().join("extract");
    let entry = package::extract(&package_path, &info.digest, "web", &output).unwrap();
    assert!(entry.path.ends_with("index.html"));
    assert_eq!(fs::read(output.join("game.bin")).unwrap(), asset);
    let report = test_package(&package_path).unwrap();
    assert_eq!(report.results[0].files, 2);

    let changed = temp.path().join("changed.ewz");
    rewrite(&package_path, &changed, |name, bytes, _| {
        if name == "manifest.json" {
            let mut manifest: Value = serde_json::from_slice(bytes).unwrap();
            manifest["format"] = "exewiz-1".into();
            for record in manifest["builds"][0]["files"].as_array_mut().unwrap() {
                record.as_object_mut().unwrap().remove("codec");
            }
            *bytes = serde_json::to_vec(&manifest).unwrap();
        }
    });
    let error = format!("{:#}", package::inspect(&changed).unwrap_err());
    assert!(error.contains("signature verification failed"), "{error}");
}

#[test]
fn invalid_zipwiz_streams_and_unsupported_zip_methods_are_rejected() {
    let temp = tempdir().unwrap();
    let recipe = website(&temp.path().join("website"));
    let asset = noise(48_000).repeat(4);
    fs::write(recipe.sources[0].root.join("game.bin"), &asset).unwrap();
    let package_path = temp.path().join("game.ewz");
    package::pack_with_compression(&recipe, &package_path, None, true).unwrap();

    let asset_name = "payload/web/game.bin";
    let trailing = temp.path().join("trailing.ewz");
    rewrite(&package_path, &trailing, |name, bytes, _| {
        if name == asset_name {
            bytes.extend_from_slice(b"trailing");
        }
    });
    let error = format!("{:#}", package::inspect(&trailing).unwrap_err());
    assert!(error.contains("Trailing data in ZipWiz payload"), "{error}");

    let oversized = temp.path().join("oversized.ewz");
    let longer = zstd::stream::encode_all(Cursor::new(asset.repeat(2)), 1).unwrap();
    rewrite(&package_path, &oversized, |name, bytes, _| {
        if name == asset_name {
            *bytes = longer.clone();
        }
    });
    let error = format!("{:#}", package::inspect(&oversized).unwrap_err());
    assert!(
        error.contains("expanded beyond its declared length"),
        "{error}"
    );

    let wrong = temp.path().join("wrong.ewz");
    rewrite(&package_path, &wrong, |name, bytes, _| {
        if name == asset_name {
            let last = bytes.last_mut().unwrap();
            *last ^= 1;
        }
    });
    let error = format!("{:#}", package::inspect(&wrong).unwrap_err());
    assert!(error.contains("Decode ZipWiz payload"), "{error}");

    let bad_method = temp.path().join("bad-method.ewz");
    rewrite(&package_path, &bad_method, |name, _, method| {
        if name == "manifest.json" {
            *method = CompressionMethod::Bzip2;
        }
    });
    let error = format!("{:#}", package::inspect(&bad_method).unwrap_err());
    assert!(
        error.contains("Unsupported ZIP central directory entry"),
        "{error}"
    );
}
