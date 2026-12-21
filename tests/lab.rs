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
        for path in zip.file_names() {
            assert!(
                [
                    "json", "c", "cpp", "cs", "csproj", "go", "mod", "rs", "py", "mjs", "java",
                    "h", "hpp"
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
