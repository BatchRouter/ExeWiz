//! Exercise the independent source lab from outside the application tree.
use std::fs;
use std::process::Command;

#[test]
fn relocated_ordinary_project_keeps_paths_assets_and_exit_status() {
    let dir = tempfile::tempdir().unwrap();
    let root = dir.path();
    let app = root.join("ordinary project");
    fs::create_dir_all(app.join("src")).unwrap();
    fs::create_dir_all(app.join("assets")).unwrap();
    fs::write(
        app.join("src/main.rs"),
        r#"mod model;
fn main() {
    let value = model::value();
    println!("{value} {}", std::env::args().nth(1).unwrap());
    std::process::exit(7)
}"#,
    )
    .unwrap();
    fs::write(
        app.join("src/model.rs"),
        r#"pub fn value() -> String {
    std::fs::read_to_string("assets/label.txt").unwrap()
}"#,
    )
    .unwrap();
    fs::write(app.join("assets/label.txt"), "hello").unwrap();
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(root)
            .arg("lab")
            .args(args)
            .output()
            .unwrap()
    };
    let path = "source demo.ewz";
    let out = run(&["pack-project", "ordinary project", path]);
    assert!(
        out.status.success(),
        "{}",
        String::from_utf8_lossy(&out.stderr)
    );
    let line = String::from_utf8(out.stdout).unwrap();
    let digest = line.split_whitespace().next().unwrap();
    assert_eq!(digest.len(), 64);
    assert!(
        !run(&["pack-project", "ordinary project", path])
            .status
            .success()
    );
    assert!(
        run(&["pack-project", "ordinary project", "other.ewz"])
            .status
            .success()
    );
    assert_eq!(
        fs::read(root.join(path)).unwrap(),
        fs::read(root.join("other.ewz")).unwrap()
    );
    fs::remove_dir_all(&app).unwrap();
    let name = format!("ordinary{}", std::env::consts::EXE_SUFFIX);
    let recipe = serde_json::json!({"build":[["rustc","src/main.rs","-o", name]],"run":[format!("./{name}")]});
    fs::write(root.join("recipe.json"), recipe.to_string()).unwrap();
    let launch = |hash| {
        run(&[
            "run-project",
            path,
            "--recipe",
            "recipe.json",
            "--sha256",
            hash,
            "--",
            "spaces 雪",
        ])
    };
    let denied = launch("wrong");
    assert!(!denied.status.success() && denied.stdout.is_empty());
    assert!(String::from_utf8_lossy(&denied.stderr).contains("digest"));
    let result = launch(digest);
    assert_eq!(
        result.status.code(),
        Some(7),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    assert_eq!(
        String::from_utf8(result.stdout).unwrap().trim(),
        "hello spaces 雪"
    );
    assert!(!root.join(name).exists());
}

#[test]
fn reject_unclean_source_trees() {
    let dir = tempfile::tempdir().unwrap();
    let app = dir.path().join("app");
    fs::create_dir(&app).unwrap();
    for file in [
        ".env",
        "secret.ewz-key",
        "installed.ewz",
        "build",
        "bad.bin",
    ] {
        let path = app.join(file);
        fs::write(&path, if file == "bad.bin" { b"\x00" } else { b"x" }).unwrap();
        let out = Command::new(env!("CARGO_BIN_EXE_ewiz"))
            .current_dir(dir.path())
            .args(["lab", "pack-project", "app", "unexpected.ewz"])
            .output()
            .unwrap();
        assert!(!out.status.success(), "{file}");
        assert!(!dir.path().join("unexpected.ewz").exists());
        fs::remove_file(path).unwrap();
    }
}

#[test]
fn installed_project_keeps_caller_directory_and_checks_both_pins() {
    use sha2::{Digest, Sha256};
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let caller = root.join("caller 雪");
    let source = root.join("source");
    fs::create_dir(&caller).unwrap();
    fs::create_dir(&source).unwrap();
    let main = source.join("main.rs");
    fs::write(
        &main,
        r#"fn main() {
        let path = std::env::args_os().nth(1).unwrap();
        std::fs::write(path, std::fs::read("input.txt").unwrap()).unwrap();
        std::process::exit(7);
    }"#,
    )
    .unwrap();
    let app = root.join(format!("native app{}", std::env::consts::EXE_SUFFIX));
    assert!(
        Command::new("rustc")
            .arg(&main)
            .arg("-o")
            .arg(&app)
            .current_dir(root)
            .status()
            .unwrap()
            .success()
    );
    let package = root.join("source.ewz");
    let tool = env!("CARGO_BIN_EXE_ewiz");
    assert!(
        Command::new(tool)
            .args(["lab", "pack-project"])
            .arg(source)
            .arg(&package)
            .output()
            .unwrap()
            .status
            .success()
    );
    fs::write(caller.join("input.txt"), "preserve me").unwrap();
    let digest = |path| hex::encode(Sha256::digest(fs::read(path).unwrap()));
    let hash = digest(&package);
    let pin = digest(&app);
    let output = caller.join("résultat 雪.bin");
    let recipe = root.join("local.json");
    let run = |package_hash: &str, data: serde_json::Value| {
        fs::write(&recipe, data.to_string()).unwrap();
        Command::new(tool)
            .current_dir(&caller)
            .args(["lab", "run-project"])
            .arg(&package)
            .arg("--recipe")
            .arg(&recipe)
            .args(["--sha256", package_hash, "--", "résultat 雪.bin"])
            .output()
            .unwrap()
    };
    let valid = serde_json::json!({"build":[], "run":[app], "installed_sha256":pin});
    let wrong = "0".repeat(64);
    for (expected, recipe, message) in [
        (&wrong, valid.clone(), "project digest"),
        (
            &hash,
            serde_json::json!({"build":[], "run":[app], "installed_sha256":wrong}),
            "reviewed build",
        ),
        (
            &hash,
            serde_json::json!({"build":[], "run":["./tool"], "installed_sha256":pin}),
            "absolute executable",
        ),
        (
            &hash,
            serde_json::json!({"build":[["missing-tool"]], "run":[app], "installed_sha256":pin}),
            "no build steps",
        ),
    ] {
        let denied = run(expected, recipe);
        assert!(!denied.status.success() && denied.stdout.is_empty() && !output.exists());
        assert!(String::from_utf8_lossy(&denied.stderr).contains(message));
    }
    let result = run(&hash, valid);
    assert_eq!(result.status.code(), Some(7));
    assert!(result.stdout.is_empty() && result.stderr.is_empty());
    assert_eq!(fs::read(output).unwrap(), b"preserve me");
}
