use exewiz::{Entry, Info, sdk};
use serde_json::Value;
use std::io::Write;
use std::path::Path;
use std::process::{Command, Output, Stdio};
use tempfile::TempDir;

struct Lab(TempDir);

impl Lab {
    fn new() -> Self {
        Self(tempfile::tempdir().unwrap())
    }

    fn sdk(&self, id: &str, args: &[&str], input: Option<&[u8]>) -> Output {
        let mut cmd = Command::new(env!("CARGO_BIN_EXE_ewiz"));
        cmd.current_dir(self.0.path())
            .env("EXEWIZ_HOME", self.0.path().join("profile"))
            .env("EXEWIZ_SDK_VERSION", sdk::VERSION)
            .env("EXEWIZ_APP_ID", id)
            .env("EXEWIZ_APP_NAME", "Local demo")
            .env("EXEWIZ_APP_TARGET", "test-target")
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .stdin(if input.is_some() {
                Stdio::piped()
            } else {
                Stdio::null()
            })
            .arg("sdk")
            .args(args);
        let mut child = cmd.spawn().unwrap();
        if let Some(input) = input {
            child.stdin.take().unwrap().write_all(input).unwrap();
        }
        child.wait_with_output().unwrap()
    }
}

fn output(result: Output) -> String {
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    String::from_utf8(result.stdout).unwrap()
}

fn fails(result: Output, why: &str) {
    assert!(!result.status.success());
    let stderr = String::from_utf8_lossy(&result.stderr);
    assert!(stderr.contains(why), "{stderr}");
}

#[test]
fn desktop_services_require_native_context_and_desktop_support() {
    let lab = Lab::new();
    let expected_error = if cfg!(feature = "desktop") {
        "available to native apps"
    } else {
        "desktop support"
    };
    for args in [
        &["dialog", "open"][..],
        &["clipboard", "read"][..],
        &["clipboard", "write"][..],
        &["message", "Fixture"][..],
    ] {
        // The fabricated target is unsupported. No clipboard or dialog is opened.
        fails(lab.sdk("org.exewiz.sdk-one", args, None), expected_error);
    }
}

#[test]
fn cli_queries_updates_and_isolates_sdk_state() {
    let lab = Lab::new();
    let app = "org.exewiz.sdk-one";
    let other = "org.exewiz.sdk-two";
    let metadata: Value = serde_json::from_str(&output(lab.sdk(app, &["info"], None))).unwrap();
    assert_eq!(metadata["EXEWIZ_SDK_VERSION"], sdk::VERSION);
    assert_eq!(metadata["EXEWIZ_APP_ID"], app);
    assert_eq!(metadata["EXEWIZ_APP_NAME"], "Local demo");

    output(lab.sdk(
        app,
        &["settings", "set", "ui", r#"{"dark":true,"scale":1.5}"#],
        None,
    ));
    let settings: Value =
        serde_json::from_str(&output(lab.sdk(app, &["settings", "get", "ui"], None))).unwrap();
    assert_eq!(settings, serde_json::json!({"dark": true, "scale": 1.5}));
    assert_eq!(
        output(lab.sdk(other, &["settings", "get", "ui"], None)).trim(),
        "null"
    );
    output(lab.sdk(app, &["settings", "remove", "ui"], None));
    assert_eq!(
        output(lab.sdk(app, &["settings", "get", "ui"], None)).trim(),
        "null"
    );

    let contents = "Türmchen\nfirst level 🎮\n";
    output(lab.sdk(
        app,
        &["save", "write", "checkpoint"],
        Some(contents.as_bytes()),
    ));
    assert_eq!(
        output(lab.sdk(app, &["save", "read", "checkpoint"], None)),
        contents
    );
    fails(
        lab.sdk(other, &["save", "read", "checkpoint"], None),
        "No such save slot",
    );
    fails(
        lab.sdk(app, &["save", "read", "../checkpoint"], None),
        "Use a save slot",
    );
    fails(
        lab.sdk(app, &["save", "write", "checkpoint"], Some(&[0xFF])),
        "must be UTF-8",
    );
    assert_eq!(
        output(lab.sdk(app, &["save", "read", "checkpoint"], None)),
        contents
    );
}

#[test]
fn sdk_child_environment_is_stable_across_versions_and_entry_paths() {
    // The test subprocess owns its EXEWIZ_HOME value. Other tests may run concurrently.
    let lab = Lab::new();
    let child = Command::new(std::env::current_exe().unwrap())
        .arg("--exact")
        .arg("sdk_environment_fixture")
        .arg("--nocapture")
        .env("EXEWIZ_SDK_TEST_PROFILE", lab.0.path())
        .env("EXEWIZ_HOME", lab.0.path().join("profile"))
        .output()
        .unwrap();
    output(child);
}

#[test]
fn sdk_environment_fixture() {
    let Some(sandbox) = std::env::var_os("EXEWIZ_SDK_TEST_PROFILE") else {
        return;
    };
    let sandbox = Path::new(&sandbox);
    let mut info = Info {
        format: "exewiz-1".into(),
        id: "org.exewiz.sdk".into(),
        name: "SDK demo".into(),
        version: "1.0.0".into(),
        mode: "run".into(),
        update: None,
        targets: vec!["test-target".into()],
        signer: None,
        digest: String::new(),
    };
    let parent = sandbox.join("a");
    let mut entry = Entry {
        path: parent.join("fixture"),
        target: "test-target".into(),
    };
    let old = sdk::environment(&info, &entry).unwrap();
    assert_eq!(Path::new(&old["EXEWIZ_APP_ROOT"]), parent.as_path());
    assert_eq!(old["EXEWIZ_APP_MODE"], "run");
    assert_eq!(old["EXEWIZ_APP_TARGET"], "test-target");
    for name in [
        "EXEWIZ_DATA_DIR",
        "EXEWIZ_CONFIG_DIR",
        "EXEWIZ_SAVE_DIR",
        "EXEWIZ_CACHE_DIR",
    ] {
        let path = Path::new(&old[name]);
        assert!(path.is_dir());
        assert!(path.starts_with(sandbox.join("profile").canonicalize().unwrap()));
    }
    assert_eq!(sdk::read_save(&old, "slot_1").unwrap(), None);
    sdk::write_save(&old, "slot_1", "original").unwrap();

    info.version = "1.1.0".into();
    entry.path = sandbox.join("b").join("fixture");
    let new = sdk::environment(&info, &entry).unwrap();
    assert_eq!(new["EXEWIZ_APP_VERSION"], "1.1.0");
    assert_ne!(new["EXEWIZ_APP_ROOT"], old["EXEWIZ_APP_ROOT"]);
    assert_eq!(new["EXEWIZ_SAVE_DIR"], old["EXEWIZ_SAVE_DIR"]);
    assert_eq!(
        sdk::read_save(&new, "slot_1").unwrap().as_deref(),
        Some("original")
    );
    assert!(sdk::write_save(&new, "slot_1", &"x".repeat(1024 * 1024 + 1)).is_err());
    assert_eq!(
        sdk::read_save(&new, "slot_1").unwrap().as_deref(),
        Some("original")
    );
    #[cfg(unix)]
    {
        let outside = sandbox.join("original.txt");
        std::fs::write(&outside, "outside").unwrap();
        let link = Path::new(&new["EXEWIZ_SAVE_DIR"]).join("slot-link.txt");
        std::os::unix::fs::symlink(&outside, link).unwrap();
        assert!(sdk::read_save(&new, "link").is_err());
        assert!(sdk::write_save(&new, "link", "changed").is_err());
        assert_eq!(std::fs::read_to_string(outside).unwrap(), "outside");
    }
}
