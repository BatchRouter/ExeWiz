//! Exercise the demo archive boundary through the public CLI.
use std::fs;
use std::process::Command;

#[test]
fn lab_only_builds_exact_source_fixtures() {
    let lab = tempfile::tempdir().unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(lab.path())
            .env("EXEWIZ_HOME", lab.path().join("profile"))
            .args(args)
            .output()
            .unwrap()
    };
    assert!(run(&["lab", "pack", "first"]).status.success());
    assert!(!run(&["lab", "pack", "first"]).status.success());
    assert!(run(&["lab", "pack", "second"]).status.success());
    let samples = lab.path().join("first");
    assert_eq!(fs::read_dir(&samples).unwrap().count(), 8);
    for lang in ["c", "cpp", "csharp", "go", "rust", "python", "js", "java"] {
        let name = format!("Tally-{lang}.ewz");
        let mut bytes = fs::read(samples.join(&name)).unwrap();
        assert_eq!(
            bytes,
            fs::read(lab.path().join("second").join(&name)).unwrap()
        );
        let zip = zip::ZipArchive::new(std::io::Cursor::new(&bytes)).unwrap();
        assert!(zip.index_for_name("assets/counter/limit.txt").is_some());
        assert!(zip.len() >= 7);
        for path in zip.file_names() {
            assert!(
                [
                    "json", "c", "cpp", "cs", "csproj", "go", "mod", "rs", "py", "mjs", "java",
                    "h", "hpp", "txt", "toml"
                ]
                .contains(&path.unwrap().rsplit('.').next().unwrap())
            );
        }
        let middle = bytes.len() / 2;
        bytes[middle] ^= 1;
        fs::write(lab.path().join("tampered.ewz"), bytes).unwrap();
        let out = run(&["lab", "check", "tampered.ewz"]);
        assert!(!out.status.success());
        assert!(String::from_utf8_lossy(&out.stderr).contains("Unrecognized package"));
    }
    let out = run(&["lab", "check", "first/Tally-rust.ewz"]);
    assert!(
        out.status.success(),
        "{}",
        String::from_utf8_lossy(&out.stderr)
    );
    assert!(String::from_utf8_lossy(&out.stdout).contains("PASS rust (native)"));
}

#[test]
fn terminal_tally_preserves_state_and_requires_consent() {
    let dir = tempfile::tempdir().unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(dir.path())
            .env("EXEWIZ_HOME", dir.path().join("profile"))
            .args(args)
            .output()
            .unwrap()
    };
    assert!(run(&["lab", "pack", "samples"]).status.success());
    let file = "samples/Tally-rust.ewz";
    assert!(!run(&[file, "--yes", "add"]).status.success());
    assert!(
        !run(&["exec", "--yes", file, "--", "unknown"])
            .status
            .success()
    );
    for (action, expected) in [("add", "1"), ("add", "2"), ("undo", "1"), ("reset", "0")] {
        let out = run(&["exec", "--yes", file, "--", action]);
        assert!(
            out.status.success(),
            "{}",
            String::from_utf8_lossy(&out.stderr)
        );
        assert_eq!(String::from_utf8_lossy(&out.stdout).trim(), expected);
    }
}

#[test]
fn independent_source_needs_its_own_digest_and_explicit_run() {
    let dir = tempfile::tempdir().unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(dir.path())
            .env("EXEWIZ_HOME", dir.path().join("profile"))
            .args(args)
            .output()
            .unwrap()
    };
    fs::write(
        dir.path().join("own.rs"),
        r#"fn main() {
            let input: Vec<_> = std::env::args().skip(1).collect();
            assert_eq!(input, ["--literal", "Å 雪 $(echo)", ""]);
            std::fs::write("receipt", b"ran once").unwrap();
            println!("answer");
            eprintln!("diagnostic");
            std::process::exit(37);
        }"#,
    )
    .unwrap();
    let packed = run(&["lab", "pack-source", "own.rs", "own.ewz"]);
    assert!(packed.status.success());
    let report = String::from_utf8(packed.stdout).unwrap();
    let digest = report.split_whitespace().next().unwrap();
    let receipt = dir.path().join("receipt");
    let output = format!("built{}", std::env::consts::EXE_SUFFIX);
    assert!(!run(&["exec", "--yes", "own.ewz"]).status.success());
    assert!(
        !run(&["lab", "run-source", "own.ewz", "--sha256", &"0".repeat(64)])
            .status
            .success()
    );
    let compile = run(&[
        "lab",
        "compile-source",
        "own.ewz",
        "--sha256",
        digest,
        &output,
    ]);
    assert!(
        compile.status.success(),
        "{}",
        String::from_utf8_lossy(&compile.stderr)
    );
    assert!(dir.path().join(&output).is_file());
    assert!(!receipt.exists());
    let result = run(&[
        "lab",
        "run-source",
        "own.ewz",
        "--sha256",
        digest,
        "--",
        "--literal",
        "Å 雪 $(echo)",
        "",
    ]);
    assert_eq!(result.status.code(), Some(37));
    assert_eq!(result.stdout, b"answer\n");
    assert_eq!(result.stderr, b"diagnostic\n");
    assert_eq!(fs::read(receipt).unwrap(), b"ran once");
}
