use std::fs;
use std::path::Path;
use std::process::{Command, Output};

use exewiz::package;
use tempfile::tempdir;

fn ewiz(root: &Path) -> Command {
    let mut command = Command::new(env!("CARGO_BIN_EXE_ewiz"));
    command
        .current_dir(root)
        .env("EXEWIZ_HOME", root.join("profile"));
    command
}

fn passed(output: Output) {
    assert!(
        output.status.success(),
        "stdout: {}\nstderr: {}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
}

#[test]
fn build_web_from_current_directory_defaults_outside_payload() {
    let workspace = tempdir().unwrap();
    let web = workspace.path().join("Demo");
    fs::create_dir(&web).unwrap();
    fs::write(web.join("index.html"), "<h1>demo</h1>").unwrap();
    let mut command = ewiz(workspace.path());
    passed(
        command
            .current_dir(&web)
            .args(["build", "--universal", "--test"])
            .output()
            .unwrap(),
    );
    let info = package::inspect(&workspace.path().join("Demo-1.0.0.ewz")).unwrap();
    assert_eq!(info.targets, ["web"]);
    assert_eq!(info.name, "Demo");
}

#[test]
fn stage_lua_then_build_same_export_without_recompiling() {
    let workspace = tempdir().unwrap();
    let root = workspace.path();
    fs::write(root.join("Game.LUA"), "print('portable')\n").unwrap();
    fs::write(root.join("sibling.txt"), "file outside the portable input").unwrap();
    passed(
        ewiz(root)
            .args(["stage", "Game.LUA", "-o", "stage output"])
            .output()
            .unwrap(),
    );
    assert_eq!(
        fs::read_to_string(root.join("stage output/lua.entry")).unwrap(),
        "Game.LUA\n"
    );
    assert!(!root.join("stage output/lua/sibling.txt").exists());
    passed(
        ewiz(root)
            .args([
                "build",
                "stage output",
                "-o",
                "Game.ewz",
                "--test",
                "--install",
                "--id",
                "org.example.game",
                "--name",
                "My game",
                "--version",
                "2.0.0",
            ])
            .output()
            .unwrap(),
    );
    let package_path = root.join("Game.ewz");
    let info = package::inspect(&package_path).unwrap();
    assert_eq!(info.targets, ["lua"]);
    assert_eq!(info.id, "org.example.game");
    assert_eq!(info.name, "My game");
    assert_eq!(info.mode, "install");
    assert_eq!(info.version, "2.0.0");
    let entry =
        package::extract(&package_path, &info.digest, "lua", &root.join("extracted")).unwrap();
    assert_eq!(
        fs::read_to_string(entry.path).unwrap(),
        "print('portable')\n"
    );
    let duplicate = ewiz(root)
        .args(["stage", "Game.LUA", "-o", "stage output"])
        .output()
        .unwrap();
    assert!(
        !duplicate.status.success(),
        "A second stage must not overwrite the first"
    );
}

#[test]
fn builds_explicit_wat_into_a_wasi_package() {
    let workspace = tempdir().unwrap();
    let root = workspace.path();
    fs::write(
        root.join("greeting.wat"),
        include_bytes!("../examples/portable/Greeting/main.wat"),
    )
    .unwrap();
    passed(
        ewiz(root)
            .args(["build", "greeting.wat", "-o", "Greeting.ewz", "--test"])
            .output()
            .unwrap(),
    );
    let path = root.join("Greeting.ewz");
    let info = package::inspect(&path).unwrap();
    assert_eq!(info.targets, ["wasi"]);
    let entry = package::extract(&path, &info.digest, "wasi", &root.join("extracted")).unwrap();
    assert_eq!(entry.path.file_name().unwrap(), "greeting.wasm");
    assert!(fs::read(entry.path).unwrap().starts_with(b"\0asm"));
}

#[test]
fn incomplete_native_exports_cannot_produce_a_release() {
    let workspace = tempdir().unwrap();
    let root = workspace.path();
    fs::create_dir_all(root.join("export/windows-x64")).unwrap();
    fs::write(root.join("export/windows-x64.entry"), "Game.exe\n").unwrap();
    fs::write(root.join("export/windows-x64/Game.exe"), "not native").unwrap();
    let output = ewiz(root)
        .args(["build", "export", "-o", "Game.ewz"])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("Missing windows-arm64 build"));
    assert!(!root.join("Game.ewz").exists());
}

#[test]
fn rejects_traversal_in_an_export_marker() {
    let workspace = tempdir().unwrap();
    let root = workspace.path();
    fs::create_dir_all(root.join("export/web")).unwrap();
    fs::write(root.join("export/web.entry"), "../index.html\n").unwrap();
    fs::write(root.join("export/index.html"), "<h1>outside payload</h1>").unwrap();
    let output = ewiz(root)
        .args(["build", "export", "-o", "Game.ewz"])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(!root.join("Game.ewz").exists());
}

#[test]
fn rejects_staging_below_the_payload_directory_before_writing() {
    let workspace = tempdir().unwrap();
    let web = workspace.path().join("Demo");
    fs::create_dir(&web).unwrap();
    fs::write(web.join("index.html"), "<h1>demo</h1>").unwrap();
    let output = ewiz(workspace.path())
        .current_dir(&web)
        .args(["stage", ".", "-o", "inside-source"])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("outside the source folder"));
    assert!(!web.join("inside-source").exists());
}
