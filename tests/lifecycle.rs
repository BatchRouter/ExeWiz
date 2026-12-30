//! Exercise the public CLI with its own profile, no real file associations or network.
use exewiz::{App, Info};
use std::fs;
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::TempDir;

struct Lab(TempDir);

impl Lab {
    fn new() -> Self {
        let dir = tempfile::tempdir().unwrap();
        fs::create_dir(dir.path().join("game")).unwrap();
        fs::write(
            dir.path().join("game/index.html"),
            "<!doctype html><title>Fixture</title>Draw",
        )
        .unwrap();
        Self(dir)
    }
    fn path(&self) -> &Path {
        self.0.path()
    }
    fn call(&self, profile: &str, args: &[&str]) -> Output {
        Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .args(args)
            .current_dir(self.path())
            .env("EXEWIZ_HOME", self.path().join(profile))
            .env("XDG_DATA_HOME", self.path().join("linux-data"))
            .env("XDG_CONFIG_HOME", self.path().join("linux-config"))
            .stdin(Stdio::null())
            .output()
            .unwrap()
    }
    fn ok(&self, args: &[&str]) -> Vec<u8> {
        let out = self.call("user", args);
        assert!(
            out.status.success(),
            "{args:?}: {}",
            String::from_utf8_lossy(&out.stderr)
        );
        out.stdout
    }
    fn fails(&self, args: &[&str], why: &str) {
        let out = self.call("user", args);
        assert!(!out.status.success(), "{args:?} should fail");
        let text = String::from_utf8_lossy(&out.stderr);
        assert!(text.contains(why), "{text}");
    }
    fn release(&self, profile: &str, version: &str, filename: &str) {
        let source = self.path().join("latest.ewiz");
        let out = self.call(
            profile,
            &[
                "quick",
                "game",
                "--name",
                "Fixture",
                "--id",
                "org.exewiz.test-game",
                "--version",
                version,
                "--update",
                source.to_str().unwrap(),
                "-o",
                filename,
            ],
        );
        assert!(
            out.status.success(),
            "{}",
            String::from_utf8_lossy(&out.stderr)
        );
    }
    fn version(&self, file: &str) -> String {
        serde_json::from_slice::<Info>(&self.ok(&["inspect", file]))
            .unwrap()
            .version
    }
    fn library(&self) -> Vec<App> {
        serde_json::from_slice(&self.ok(&["list"])).unwrap()
    }
}

#[test]
fn inventory_tracks_receipt_changes_and_never_grants_permissions() {
    let lab = Lab::new();
    let inventory = || -> Vec<serde_json::Value> {
        serde_json::from_slice(&lab.ok(&["list", "--inventory"])).unwrap()
    };
    assert!(inventory().is_empty());
    lab.release("user", "1.0.0", "original.ewz");
    lab.ok(&["install", "original.ewz", "--yes"]);
    let full = lab.library().pop().unwrap();
    let expected = serde_json::json!({
        "info": full.info, "path": full.path, "installed": true
    });
    assert_eq!(inventory().as_slice(), std::slice::from_ref(&expected));
    // Missing or malformed receipts must not hide a valid installed app.
    let receipt = fs::read_dir(lab.path().join("user/receipts"))
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    let saved = fs::read(&receipt).unwrap();
    fs::write(&receipt, b"broken").unwrap();
    assert_eq!(inventory().as_slice(), std::slice::from_ref(&expected));
    fs::remove_file(&receipt).unwrap();
    assert_eq!(inventory(), [expected]);
    fs::write(&receipt, saved).unwrap();
    lab.release("user", "2.0.0", "new.ewz");
    fs::copy(lab.path().join("new.ewz"), &full.path).unwrap();
    assert_eq!(inventory()[0]["info"]["version"], "2.0.0");
    assert!(!lab.library()[0].approved);
    // A broken managed file must fail the inventory, never become Install.
    fs::write(&full.path, b"not a package").unwrap();
    lab.fails(&["list", "--inventory"], "Cannot check");
}

#[test]
fn zipwiz_cli_compares_complete_packages_and_can_update_installed_apps() {
    let lab = Lab::new();
    let fallback = lab.ok(&[
        "quick",
        "game",
        "-o",
        "tiny.ewz",
        "--compression",
        "zipwiz",
        "--test",
    ]);
    assert!(String::from_utf8_lossy(&fallback).contains("kept the standard package"));
    lab.fails(
        &["quick", "game", "-o", "bad.ewz", "--compression", "unknown"],
        "invalid value",
    );
    lab.release("user", "1.0.0", "original.ewz");
    lab.ok(&["install", "original.ewz", "--yes"]);
    fs::write(
        lab.path().join("game/level.txt"),
        "a room with a blue lantern\n".repeat(8192),
    )
    .unwrap();
    let recipe = serde_json::json!({
        "id":"org.exewiz.test-game", "name":"Fixture", "version":"1.1.0", "mode":"run",
        "update":lab.path().join("latest.ewiz"),
        "sources":[{"target":"web","root":"game","entry":"index.html"}]
    });
    fs::write(lab.path().join("project.json"), recipe.to_string()).unwrap();
    let report = lab.ok(&[
        "pack",
        "project.json",
        "-o",
        "latest.ewiz",
        "--compression",
        "zipwiz",
        "--test",
    ]);
    let text = String::from_utf8_lossy(&report);
    assert!(
        text.contains("ZipWiz saved") && text.contains("Signature verified"),
        "{text}"
    );
    lab.ok(&["update", "org.exewiz.test-game"]);
    assert_eq!(lab.library()[0].info.version, "1.1.0");
    assert_eq!(lab.version("original.ewz"), "1.0.0");
}

#[test]
fn dotnet_rejects_bad_inputs_before_running_the_sdk() {
    let lab = Lab::new();
    fs::write(lab.path().join("game/Game.csproj"), "").unwrap();
    lab.fails(&["dotnet", "game/index.html", "-o", "build"], ".csproj");
    lab.fails(
        &["dotnet", "game/Game.csproj", "-o", "game"],
        "already exists",
    );
    lab.fails(
        &["dotnet", "game/Game.csproj", "-o", "game/obj/build"],
        "outside the project",
    );
    lab.fails(
        &[
            "dotnet",
            "game/Game.csproj",
            "-o",
            "build",
            "--id",
            "invalid id",
        ],
        "Application ID",
    );
    lab.fails(
        &[
            "dotnet",
            "game/Game.csproj",
            "-o",
            "build",
            "--assembly",
            "dir/Game",
        ],
        "without directories",
    );
    assert!(!lab.path().join("build").exists());
    assert!(!lab.path().join("game/obj").exists());
}

#[test]
fn terminal_commands_work_without_an_interactive_console() {
    let lab = Lab::new();
    assert!(String::from_utf8_lossy(&lab.ok(&[])).contains("tui"));
    lab.fails(&["tui"], "interactive terminal");
    let built = lab.ok(&["quick", "game", "-o", "My Game.EwZ", "--test"]);
    assert!(String::from_utf8_lossy(&built).contains("PASS"));
    let out = lab.call("tester", &["test", "My Game.EwZ", "--json"]);
    assert!(out.status.success());
    let result: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    assert_eq!(result["ok"], true);
    assert_eq!(result["executed"], false);
    assert_eq!(result["report"]["results"][0]["entry"], "index.html");
    assert!(!lab.path().join("tester").exists());
    lab.ok(&["install", "My Game.EwZ", "--yes"]);
    assert_eq!(lab.library()[0].info.id, "local.game");
    lab.ok(&["remove", "local.game", "--yes"]);
    fs::write(lab.path().join("My Game.EwZ"), b"incomplete").unwrap();
    let bad = lab.call("tester", &["test", "My Game.EwZ", "--json"]);
    assert!(!bad.status.success());
    let failure: serde_json::Value = serde_json::from_slice(&bad.stdout).unwrap();
    assert_eq!(failure["ok"], false);
    assert!(failure["error"].as_str().unwrap().contains("Verify"));
    assert!(!lab.path().join("tester").exists());
}

#[test]
fn short_extension_preserves_update_consent() {
    let lab = Lab::new();
    lab.release("publisher", "1.0.0", "For Testing.ewz");
    lab.release("publisher", "2.0.0", "latest.ewiz");
    lab.ok(&["updates", "For Testing.ewz", "on"]);
    lab.ok(&["test", "For Testing.ewz"]);
    assert_eq!(lab.version("For Testing.ewz"), "1.0.0");
    lab.ok(&["update", "For Testing.ewz"]);
    assert_eq!(lab.version("For Testing.ewz"), "2.0.0");
}

#[test]
fn signed_updates_are_independent_for_portable_and_installed_copies() {
    let lab = Lab::new();
    lab.release("publisher", "1.0.0", "first.ewiz");
    lab.release("publisher", "1.1.0", "latest.ewiz");
    lab.fails(&["run", "first.ewiz"], "Cancelled");
    lab.fails(&["install", "first.ewiz"], "Cancelled");
    assert!(lab.library().is_empty());
    lab.ok(&["install", "first.ewiz", "--yes"]);
    let installed = lab.library().pop().unwrap();
    assert!(installed.installed && installed.approved && !installed.updates);
    assert_eq!(installed.info.version, "1.0.0");
    lab.ok(&["updates", &installed.info.id, "on"]);
    assert!(lab.library()[0].updates);
    lab.ok(&["update", &installed.info.id]);
    assert_eq!(lab.library()[0].info.version, "1.1.0");
    assert_eq!(lab.version("first.ewiz"), "1.0.0");
    lab.ok(&["update", "first.ewiz"]);
    assert_eq!(lab.version("first.ewiz"), "1.1.0");
    lab.ok(&["updates", &installed.info.id, "off"]);
    assert!(!lab.library()[0].updates);
    lab.ok(&["forget", &installed.info.id]);
    assert!(!lab.library()[0].approved);
    lab.ok(&["remove", &installed.info.id, "--yes"]);
    assert!(lab.library().is_empty());
    assert_eq!(lab.version("first.ewiz"), "1.1.0");
    assert!(!installed.path.exists());
}

#[test]
fn unsigned_updates_and_mismatched_signers_are_refused() {
    let lab = Lab::new();
    lab.ok(&["quick", "game", "-o", "demo.ewiz"]);
    lab.fails(&["updates", "demo.ewiz", "on"], "signed update source");
    lab.release("publisher", "1.0.0", "first.ewiz");
    lab.release("different-publisher", "2.0.0", "latest.ewiz");
    lab.fails(&["update", "first.ewiz"], "signing key");
    assert_eq!(lab.version("first.ewiz"), "1.0.0");
    fs::remove_file(lab.path().join("latest.ewiz")).unwrap();
    lab.release("publisher", "0.9.0", "latest.ewiz");
    lab.fails(&["update", "first.ewiz"], "older");
    fs::write(lab.path().join("latest.ewiz"), b"interrupted update").unwrap();
    lab.fails(&["update", "first.ewiz"], "verification");
    assert_eq!(lab.version("first.ewiz"), "1.0.0");
}

#[test]
fn external_replacement_revokes_authorization_and_update_setting() {
    let lab = Lab::new();
    lab.release("publisher", "1.0.0", "first.ewiz");
    lab.ok(&["install", "first.ewiz", "--yes", "--updates"]);
    let app = lab.library().pop().unwrap();
    assert!(app.approved && app.updates);
    lab.release("publisher", "1.1.0", "latest.ewiz");
    fs::copy(lab.path().join("latest.ewiz"), &app.path).unwrap();
    let changed = lab.library().pop().unwrap();
    assert!(!changed.approved && !changed.updates);
}

#[cfg(target_os = "linux")]
#[test]
fn opted_in_launch_upgrades_then_hands_off_the_checked_html_to_desktop() {
    use std::os::unix::fs::PermissionsExt;
    let lab = Lab::new();
    lab.release("publisher", "1.0.0", "first.ewiz");
    fs::write(
        lab.path().join("game/index.html"),
        "<!doctype html><title>Updated</title>Ready",
    )
    .unwrap();
    lab.release("publisher", "1.1.0", "latest.ewiz");
    let opener = lab.path().join("xdg-open");
    fs::write(&opener, "#!/bin/sh\nprintf '%s' \"$1\" > opened\n").unwrap();
    fs::set_permissions(&opener, fs::Permissions::from_mode(0o755)).unwrap();
    let out = Command::new(env!("CARGO_BIN_EXE_ewiz"))
        .current_dir(lab.path())
        .env("EXEWIZ_HOME", lab.path().join("user"))
        .env("PATH", lab.path())
        .args(["run", "first.ewiz", "--yes", "--remember", "--updates"])
        .output()
        .unwrap();
    assert!(
        out.status.success(),
        "{}",
        String::from_utf8_lossy(&out.stderr)
    );
    assert_eq!(lab.version("first.ewiz"), "1.1.0");
    let entry = fs::read_to_string(lab.path().join("opened")).unwrap();
    assert!(fs::read_to_string(&entry).unwrap().contains("Updated"));
    let launch = || {
        let out = Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(lab.path())
            .env("EXEWIZ_HOME", lab.path().join("user"))
            .env("PATH", lab.path())
            .args(["run", "first.ewiz"])
            .output()
            .unwrap();
        assert!(
            out.status.success(),
            "{}",
            String::from_utf8_lossy(&out.stderr)
        );
        assert_eq!(
            fs::read_to_string(lab.path().join("opened")).unwrap(),
            entry
        );
    };
    launch();
    let save = Path::new(&entry).parent().unwrap().join("savegame.json");
    fs::write(&save, "player score").unwrap();
    fs::write(&entry, "changed").unwrap();
    launch();
    assert!(fs::read_to_string(&entry).unwrap().contains("Updated"));
    let saved = fs::read_dir(lab.path().join("user/saved"))
        .unwrap()
        .next()
        .unwrap()
        .unwrap()
        .path();
    assert_eq!(
        fs::read_to_string(saved.join("app/savegame.json")).unwrap(),
        "player score"
    );
}

#[test]
fn a_second_operation_waits_for_the_first() {
    let lab = Lab::new();
    lab.ok(&["quick", "game", "-o", "demo.ewiz"]);
    fs::create_dir_all(lab.path().join("user")).unwrap();
    let busy = fs::File::create(lab.path().join("user/manager.lock")).unwrap();
    busy.lock().unwrap();
    let other = std::thread::spawn(move || {
        std::thread::sleep(std::time::Duration::from_millis(300));
        busy.unlock().unwrap();
    });
    lab.ok(&["install", "demo.ewiz", "--yes"]);
    assert!(other.is_finished());
    assert_eq!(lab.library().len(), 1);
}

#[cfg(unix)]
#[test]
fn a_package_is_as_readable_as_other_files() {
    use std::os::unix::fs::PermissionsExt;
    let lab = Lab::new();
    let mode = |name: &str| {
        let meta = fs::metadata(lab.path().join(name)).unwrap();
        meta.permissions().mode() & 0o777
    };
    lab.release("publisher", "1.0.0", "first.ewiz");
    fs::write(lab.path().join("ordinary"), "").unwrap();
    assert_eq!(mode("first.ewiz"), mode("ordinary"));
    fs::set_permissions(
        lab.path().join("first.ewiz"),
        fs::Permissions::from_mode(0o640),
    )
    .unwrap();
    lab.release("publisher", "1.1.0", "latest.ewiz");
    lab.ok(&["update", "first.ewiz"]);
    assert_eq!(lab.version("first.ewiz"), "1.1.0");
    assert_eq!(mode("first.ewiz"), 0o640);
}

#[test]
fn corrupt_copy_does_not_hide_healthy_apps() {
    let lab = Lab::new();
    lab.ok(&["quick", "game", "-o", "demo.ewiz"]);
    lab.ok(&["install", "demo.ewiz", "--yes"]);
    fs::write(lab.path().join("user/apps/invalid.ewiz"), "broken").unwrap();
    let out = lab.call("user", &["list"]);
    assert!(out.status.success());
    assert_eq!(
        serde_json::from_slice::<Vec<App>>(&out.stdout)
            .unwrap()
            .len(),
        1
    );
    assert!(String::from_utf8_lossy(&out.stderr).contains("invalid.ewiz"));
}

#[test]
fn renamed_binary_is_not_a_browser_package() {
    let lab = Lab::new();
    fs::write(lab.path().join("game/index.html"), [77, 90, 0, 1]).unwrap();
    lab.fails(&["quick", "game", "-o", "demo.ewiz"], "text HTML");
    assert!(!lab.path().join("demo.ewiz").exists());
}

#[test]
fn managed_transfers_recover_only_the_reserved_partial_file() {
    let lab = Lab::new();
    let dir = lab.path().join("user/apps");
    fs::create_dir_all(&dir).unwrap();
    let partial = dir.join(".exewiz-managed-copy.part");
    let other = dir.join("my-file.part");
    fs::write(&other, "keep").unwrap();
    lab.release("publisher", "1.0.0", "original.ewz");
    lab.release("publisher", "1.1.0", "latest.ewiz");
    for args in [
        &["install", "original.ewz", "--yes"][..],
        &["update", "org.exewiz.test-game"],
        &["remove", "org.exewiz.test-game", "--yes"],
    ] {
        fs::write(&partial, "interrupted").unwrap();
        lab.ok(args);
        assert!(!partial.exists());
        assert_eq!(fs::read(&other).unwrap(), b"keep");
    }
    fs::create_dir(&partial).unwrap();
    lab.fails(
        &["install", "original.ewz", "--yes"],
        "Unexpected managed staging path",
    );
    assert!(partial.is_dir());
    #[cfg(unix)]
    {
        fs::remove_dir(&partial).unwrap();
        std::os::unix::fs::symlink(&other, &partial).unwrap();
        lab.fails(
            &["install", "original.ewz", "--yes"],
            "Unexpected managed staging path",
        );
        assert!(partial.is_symlink());
        assert_eq!(fs::read(other).unwrap(), b"keep");
    }
}
