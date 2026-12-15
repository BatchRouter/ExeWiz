use exewiz::{Recipe, Source, package};
use std::fs::{self, File};
use std::io::{BufReader, Read, Write};
use std::path::Path;
use tempfile::tempdir;
use zip::{CompressionMethod, System, ZipArchive, ZipWriter, write::SimpleFileOptions};

fn portable(root: &Path, target: &str, entry: &str, bytes: &[u8]) -> Recipe {
    fs::create_dir(root).unwrap();
    fs::write(root.join(entry), bytes).unwrap();
    Recipe {
        id: "org.example.storage".to_owned(),
        name: "Storage Test".to_owned(),
        version: "1.0.0".to_owned(),
        mode: "run".to_owned(),
        update: None,
        sources: vec![Source {
            target: target.to_owned(),
            root: root.to_owned(),
            entry: entry.to_owned(),
        }],
    }
}

fn force_zip64_members(original: &Path, destination: &Path) {
    let mut previous = ZipArchive::new(BufReader::new(File::open(original).unwrap())).unwrap();
    let mut next = ZipWriter::new(File::create(destination).unwrap());
    for i in 0..previous.len() {
        let mut file = previous.by_index(i).unwrap();
        let mut bytes = Vec::new();
        file.read_to_end(&mut bytes).unwrap();
        let name = file.name().unwrap();
        let options = SimpleFileOptions::default()
            .system(System::Unix)
            .compression_method(CompressionMethod::Deflated)
            .unix_permissions(file.unix_mode().unwrap())
            .large_file(name.starts_with("payload/"));
        next.start_file(name, options).unwrap();
        next.write_all(&bytes).unwrap();
    }
    next.finish().unwrap();
}

#[test]
fn new_portable_targets_stage_without_a_native_executable_mode() {
    let temp = tempdir().unwrap();
    let root = temp.path();
    for (target, entry, bytes) in [
        ("wasi", "game.wasm", b"\x00asm\x01\x00\x00\x00".as_slice()),
        ("lua", "game.lua", b"return 'portable'".as_slice()),
    ] {
        let recipe = portable(&root.join(target), target, entry, bytes);
        let path = root.join(format!("{target}.ewz"));
        assert_eq!(package::check(&recipe).unwrap(), [target]);
        let info = package::pack(&recipe, &path, Some(&[86; 32])).unwrap();
        assert_eq!(info.format, "exewiz-3");
        assert_eq!(info.targets, [target]);
        assert_eq!(package::inspect(&path).unwrap().signer, info.signer);
        let output = root.join(format!("{target}-output"));
        let launched = package::extract(&path, &info.digest, target, &output).unwrap();
        assert_eq!(fs::read(launched.path).unwrap(), bytes);

        let mut archive = ZipArchive::new(BufReader::new(File::open(path).unwrap())).unwrap();
        let file = archive
            .by_name(&format!("payload/{target}/{entry}"))
            .unwrap();
        assert_eq!(file.unix_mode().unwrap() & 0o777, 0o644);
    }
}

#[test]
fn portable_targets_refuse_invalid_headers_binary_lua_and_mixed_recipes() {
    let temp = tempdir().unwrap();
    let root = temp.path();
    let mut lua = portable(&root.join("lua"), "lua", "game.lua", b"bytecode\0");
    assert!(format!("{:#}", package::check(&lua).unwrap_err()).contains("UTF-8 text without NUL"));
    fs::write(root.join("lua/game.lua"), [0xff]).unwrap();
    assert!(package::check(&lua).is_err());
    fs::write(root.join("lua/game.lua"), []).unwrap();
    assert!(package::check(&lua).is_err());
    fs::write(root.join("lua/game.lua"), b"return 1").unwrap();
    let wasi = portable(
        &root.join("wasi"),
        "wasi",
        "game.wasm",
        b"\x00asm\x0d\x00\x01\x00",
    );
    assert!(format!("{:#}", package::check(&wasi).unwrap_err()).contains("WebAssembly version 1"));
    fs::write(root.join("wasi/game.wasm"), b"\x00asm\x01\x00\x00\x00").unwrap();
    lua.sources.push(wasi.sources[0].clone());
    assert!(format!("{:#}", package::check(&lua).unwrap_err()).contains("exactly one"));
}

#[test]
fn zip64_members_work_only_in_the_expanded_format() {
    let temp = tempdir().unwrap();
    let root = temp.path();
    let lua = portable(&root.join("lua"), "lua", "game.lua", b"return 'zip64'");
    let web = portable(
        &root.join("web"),
        "web",
        "index.html",
        b"<title>ZIP32</title>",
    );
    for (recipe, label) in [(&lua, "lua"), (&web, "web")] {
        let old = root.join(format!("{label}.ewz"));
        let new = root.join(format!("{label}-zip64.ewz"));
        package::pack(recipe, &old, None).unwrap();
        force_zip64_members(&old, &new);
        let result = package::inspect(&new);
        if label == "lua" {
            let info = result.unwrap();
            assert_eq!(info.format, "exewiz-3");
            let destination = root.join("lua-data");
            let extracted = package::extract(&new, &info.digest, label, &destination).unwrap();
            assert_eq!(fs::read(extracted.path).unwrap(), b"return 'zip64'");
        } else {
            let error = format!("{:#}", result.unwrap_err());
            assert!(
                error.contains("Legacy ExeWiz format exceeds its ZIP32 storage limits"),
                "{error}"
            );
        }
    }
}
