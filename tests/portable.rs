//! Public commands, isolated receipt/SDK profiles and real portable worker processes.
use std::fs;
use std::process::{Command, Stdio};
use tempfile::TempDir;

struct Lab(TempDir);

impl Lab {
    fn new() -> Self {
        Self(tempfile::tempdir().unwrap())
    }

    fn call(&self, args: &[&str], success: bool) -> String {
        let out = Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(self.0.path())
            .env("EXEWIZ_HOME", self.0.path().join("profile"))
            .args(args)
            .stdin(Stdio::null())
            .output()
            .unwrap();
        let text = format!(
            "{}{}",
            String::from_utf8_lossy(&out.stdout),
            String::from_utf8_lossy(&out.stderr)
        );
        assert_eq!(out.status.success(), success, "{args:?} {text}");
        text
    }
    fn ok(&self, args: &[&str]) -> String {
        self.call(args, true)
    }
    fn fail(&self, args: &[&str]) -> String {
        self.call(args, false)
    }
}

#[test]
fn projects_are_writable_and_do_not_overwrite_prior_work() {
    let lab = Lab::new();
    for lang in [
        "web", "csharp", "rust", "go", "cpp", "node", "python", "java", "lua", "wasi",
    ] {
        lab.ok(&["new", lang, "--language", lang]);
        assert!(lab.0.path().join(lang).is_dir());
        lab.fail(&["new", lang, "--language", lang]);
    }
    let report = lab.ok(&["doctor", "lua", "--json"]);
    let json: serde_json::Value = serde_json::from_str(&report).unwrap();
    assert_eq!(json["executed"], false);
    assert_eq!(json["ok"], true);
    let broken = lab.fail(&["doctor", "absent", "--json"]);
    let json: serde_json::Value = serde_json::from_str(&broken).unwrap();
    assert_eq!(json["ok"], false);
}

#[test]
fn lua_saves_require_launch_and_stay_scoped_to_the_publisher() {
    let lab = Lab::new();
    lab.ok(&["new", "Counter", "--language", "lua"]);
    lab.ok(&[
        "build",
        "Counter",
        "-o",
        "Counter.ewz",
        "--sign",
        "--test",
        "--universal",
    ]);
    lab.ok(&["test", "Counter.ewz", "--json"]);
    lab.fail(&["run", "Counter.ewz"]);
    assert!(!lab.0.path().join("profile/sdk").exists());
    for (n, file) in [(1, "Counter.ewz"), (2, "Second.ewiz"), (1, "Unknown.ewz")] {
        if n == 2 {
            lab.ok(&[
                "build",
                "Counter",
                "-o",
                file,
                "--version",
                "1.1.0",
                "--sign",
            ]);
        } else if file == "Unknown.ewz" {
            lab.ok(&["build", "Counter", "-o", file]);
        }
        let output = lab.ok(&["run", file, "--yes"]);
        assert!(output.contains(&format!("{n} time(s)")), "{output}");
    }
    assert!(lab.ok(&["dev", "Counter"]).contains("time(s)"));
}

#[test]
fn opted_in_lua_update_keeps_saves_and_leaves_the_installed_version_alone() {
    let lab = Lab::new();
    let work = lab.0.path();
    let id = "org.example.visits";
    lab.ok(&["new", "Counter", "--language", "lua"]);
    let release = |version: &str, file: &str| {
        let recipe = serde_json::json!({
            "id": id, "name": "Visits", "mode": "run", "version": version,
            "update": work.join("Latest.ewz"),
            "sources": [{"target": "lua", "root": "Counter", "entry": "main.lua"}]
        });
        fs::write(work.join("recipe.json"), recipe.to_string()).unwrap();
        lab.ok(&["pack", "recipe.json", "--sign", "--test", "-o", file]);
    };
    release("1.0.0", "Visits.ewz");
    let first = lab.ok(&["run", "Visits.ewz", "--yes", "--remember"]);
    assert!(first.contains("1 time(s)"));
    lab.ok(&["install", "Visits.ewz", "--yes"]);
    release("1.1.0", "Latest.ewz");
    assert!(lab.ok(&["run", "Visits.ewz"]).contains("1.0.0"));
    lab.ok(&["updates", "Visits.ewz", "on"]);
    let updated = lab.ok(&["run", "Visits.ewz"]);
    assert!(
        updated.contains("1.1.0") && updated.contains("3 time(s)"),
        "{updated}"
    );
    // A previous launch may still be using its original, independently staged entry.
    assert_eq!(
        fs::read_dir(work.join("profile/runtime")).unwrap().count(),
        2
    );
    assert!(lab.ok(&["list"]).contains("1.0.0"));
    lab.ok(&["update", id]);
    assert!(lab.ok(&["list"]).contains("1.1.0"));
    lab.ok(&["updates", "Visits.ewz", "off"]);
    lab.ok(&["remove", id, "--yes"]);
    assert!(work.join("Visits.ewz").is_file());
}

#[test]
fn lua_rejects_bad_source_and_has_execution_limits() {
    let lab = Lab::new();
    let source = lab.0.path().join("game.lua");
    fs::write(&source, "broken = (").unwrap();
    lab.fail(&["build", "game.lua", "-o", "Bad.ewz"]);
    assert!(!lab.0.path().join("Bad.ewz").exists());
    fs::write(&source, "assert(os == nil and io == nil and package == nil and debug == nil and dofile == nil and load == nil and require == nil); print('ready')").unwrap();
    lab.ok(&["build", "game.lua", "-o", "Game.ewz"]);
    assert!(lab.ok(&["run", "Game.ewz", "--yes"]).contains("ready"));
    fs::write(&source, "while true do end").unwrap();
    lab.ok(&["build", "game.lua", "-o", "Loop.ewz", "--test"]);
    let reason = lab.fail(&["run", "Loop.ewz", "--yes"]);
    assert!(reason.contains("limit exceeded"), "{reason}");
}

#[test]
fn portable_wasi_starter_runs_and_rejects_missing_entry_and_unexpected_imports() {
    let lab = Lab::new();
    lab.ok(&["new", "Hello", "--language", "wasi"]);
    lab.ok(&["wasm", "Hello/main.wat", "-o", "other.wasm"]);
    lab.fail(&["wasm", "Hello/main.wat", "-o", "other.wasm"]);
    lab.ok(&["build", "other.wasm", "-o", "Hello.ewz", "--test"]);
    assert!(
        lab.ok(&["run", "Hello.ewz", "--yes"])
            .contains("Hello from ExeWiz!")
    );
    assert!(!lab.0.path().join("profile/sdk").exists());
    for wat in [
        r#"(module (func (export "other")))"#,
        r#"(module (import "foo" "host" (func)) (func (export "_start")))"#,
        r#"(module (import "wasi_snapshot_preview1" "unknown" (func)) (func (export "_start")))"#,
        r#"(module (import "wasi_snapshot_preview1" "fd_write" (func)) (func (export "_start")))"#,
    ] {
        fs::write(lab.0.path().join("bad.wat"), wat).unwrap();
        lab.fail(&["wasm", "bad.wat", "-o", "bad.wasm"]);
        assert!(!lab.0.path().join("bad.wasm").exists());
    }
}
