//! Exercise the real package builder and CLI using small local Linux programs.
#![cfg(target_os = "linux")]
use std::fs;
use std::io::Write;
use std::path::Path;
use std::process::{Command, Stdio};

fn cli(dir: &Path) -> Command {
    let mut cmd = Command::new(env!("CARGO_BIN_EXE_ewiz"));
    cmd.current_dir(dir)
        .env("EXEWIZ_HOME", dir.join("profile"))
        .stdin(Stdio::null());
    cmd
}

fn pack(dir: &Path, binary: &str, companion: Option<&str>) {
    let root = dir.join("bin");
    fs::create_dir(&root).unwrap();
    fs::copy(binary, root.join("app")).unwrap();
    if let Some(other) = companion {
        fs::copy(other, root.join("ewz-cli")).unwrap();
    }
    let arch = if cfg!(target_arch = "aarch64") {
        "arm64"
    } else {
        "x64"
    };
    let recipe = serde_json::json!({
        "name":"Test", "id":"org.exewiz.terminal", "version":"1.0.0", "mode":"install",
        "sources":[{"target":format!("linux-{arch}"),"root":"bin","entry":"app"}]
    });
    fs::write(dir.join("recipe.json"), recipe.to_string()).unwrap();
    let result = cli(dir)
        .args([
            "pack",
            "recipe.json",
            "--platform-specific",
            "-o",
            "Tool.ewz",
            "--test",
        ])
        .output()
        .unwrap();
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
}

#[test]
fn companion_preserves_literal_args_and_never_treats_child_options_as_consent() {
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    pack(dir, "/bin/false", Some("/bin/echo"));
    let denied = cli(dir).args(["Tool.ewz", "--yes"]).output().unwrap();
    assert!(!denied.status.success());
    assert!(denied.stdout.is_empty());
    let out = cli(dir)
        .args([
            "exec",
            "--yes",
            "Tool.ewz",
            "--",
            "--yes",
            "two words",
            "$(echo nope)",
        ])
        .output()
        .unwrap();
    assert!(
        out.status.success(),
        "{}",
        String::from_utf8_lossy(&out.stderr)
    );
    assert_eq!(out.stdout, b"--yes two words $(echo nope)\n");
    assert!(out.stderr.is_empty());
    assert!(!cli(dir).arg("Tool.ewz").status().unwrap().success());
    assert!(
        cli(dir)
            .args(["run", "Tool.ewz", "--yes", "--remember"])
            .output()
            .unwrap()
            .status
            .success()
    );
    let short = cli(dir).args(["Tool.ewz", "--", "hello"]).output().unwrap();
    assert_eq!(short.stdout, b"hello\n");
    let mut bytes = fs::read(dir.join("Tool.ewz")).unwrap();
    bytes[0] ^= 0xff;
    fs::write(dir.join("Tool.ewz"), bytes).unwrap();
    assert!(
        !cli(dir)
            .args(["exec", "--yes", "Tool.ewz"])
            .output()
            .unwrap()
            .status
            .success()
    );
}

#[test]
fn foreground_native_entry_preserves_streams_working_directory_and_status() {
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    pack(dir, "/bin/cat", None);
    let mut child = cli(dir)
        .args(["exec", "--yes", "Tool.ewz"])
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    child
        .stdin
        .take()
        .unwrap()
        .write_all(b"input\0bytes")
        .unwrap();
    let out = child.wait_with_output().unwrap();
    assert!(out.status.success());
    assert_eq!(out.stdout, b"input\0bytes");
    fs::write(dir.join("relative file"), "local data").unwrap();
    let out = cli(dir)
        .args([
            "exec",
            "--yes",
            "Tool.ewz",
            "--",
            "relative file",
            "missing",
        ])
        .output()
        .unwrap();
    assert_eq!(out.status.code(), Some(1));
    assert_eq!(out.stdout, b"local data");
    assert!(String::from_utf8_lossy(&out.stderr).contains("missing"));
}

#[test]
fn explicit_file_run_rechecks_every_staged_companion_without_granting_approval() {
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    pack(dir, "/bin/false", Some("/bin/echo"));
    let invoke = || {
        cli(dir)
            .args(["exec", "--yes", "Tool.ewz", "--", "Å雪🧭"])
            .output()
            .unwrap()
    };
    let first = invoke();
    assert!(first.status.success());
    assert_eq!(first.stdout, "Å雪🧭\n".as_bytes());
    let runtime = fs::read_dir(dir.join("profile/runtime"))
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    fs::copy("/bin/false", runtime.join("ewz-cli")).unwrap();
    let second = invoke();
    assert!(second.status.success());
    assert_eq!(second.stdout, first.stdout);
    assert!(!cli(dir).arg("Tool.ewz").output().unwrap().status.success());
}

#[test]
fn explicit_file_run_rejects_web_packages() {
    let temp = tempfile::tempdir().unwrap();
    let dir = temp.path();
    fs::create_dir(dir.join("web")).unwrap();
    fs::write(dir.join("web/index.html"), "<p>Example</p>").unwrap();
    let recipe = serde_json::json!({
        "name":"Test", "id":"org.exewiz.web", "version":"1.0.0", "mode":"run",
        "sources":[{"target":"web","root":"web","entry":"index.html"}]
    });
    fs::write(dir.join("recipe.json"), recipe.to_string()).unwrap();
    let built = cli(dir)
        .args(["pack", "recipe.json", "-o", "Web.ewz", "--test"])
        .output()
        .unwrap();
    assert!(built.status.success(), "{:?}", built.stderr);
    let output = cli(dir)
        .args(["exec", "--yes", "Web.ewz"])
        .output()
        .unwrap();
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("Use ewiz run"));
}
