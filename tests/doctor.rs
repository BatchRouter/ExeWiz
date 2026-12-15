use exewiz::{Recipe, Source, doctor, package};
use std::fs;

#[test]
fn package_and_relative_recipe_report_verified_coverage() {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path();
    let build = root.join("app");
    fs::create_dir(&build).unwrap();
    fs::write(build.join("index.html"), "<title>Hello ExeWiz</title>").unwrap();
    let recipe = Recipe {
        id: "org.test.doctor".into(),
        name: "Doctor Test".into(),
        version: "1.0.0".into(),
        mode: "run".into(),
        update: None,
        sources: vec![Source {
            target: "web".into(),
            root: "app".into(),
            entry: "index.html".into(),
        }],
    };
    let file = root.join("recipe.json");
    let original = serde_json::to_vec(&recipe).unwrap();
    fs::write(&file, &original).unwrap();
    let report = doctor::inspect(&file).unwrap();
    assert!(report.passed());
    assert_eq!(report.coverage.len(), 6);
    assert!(report.coverage.iter().all(|row| row.state == "validated"));
    let json = serde_json::to_value(&report).unwrap();
    assert_eq!(json["findings"][0]["code"], "entries");
    assert_eq!(fs::read(&file).unwrap(), original);

    let mut recipe = recipe;
    recipe.sources[0].root = build;
    let output = root.join("app.ewz");
    let info = package::pack(&recipe, &output, None).unwrap();
    let report = doctor::inspect(&output).unwrap();
    assert!(report.passed());
    assert!(report.to_string().contains(info.minimum_launcher()));
    assert!(
        report
            .findings
            .iter()
            .any(|finding| finding.code == "unsigned")
    );

    fs::write(&output, b"invalid archive").unwrap();
    assert!(!doctor::inspect(&output).unwrap().passed());
}

#[test]
fn detects_toolchains_without_reading_or_running_their_manifests() {
    let temp = tempfile::tempdir().unwrap();
    let manifests = [
        ("demo.csproj", "C# / .NET"),
        ("Cargo.toml", "Rust"),
        ("go.mod", "Go"),
        ("CMakeLists.txt", "C/C++"),
        ("pyproject.toml", "Python"),
        ("package.json", "Node / JavaScript"),
        ("pom.xml", "Java"),
    ];
    for (index, (file, language)) in manifests.into_iter().enumerate() {
        let project = temp.path().join(index.to_string());
        fs::create_dir(&project).unwrap();
        fs::write(project.join(file), "invalid and inert manifest").unwrap();
        let report = doctor::inspect(&project).unwrap();
        assert_eq!(report.project, Some(language));
        assert!(!report.passed());
        assert!(
            report
                .findings
                .iter()
                .any(|finding| finding.code == "build-dependency")
        );
        assert!(report.coverage.iter().all(|row| row.state == "unverified"));
        assert_eq!(fs::read_dir(&project).unwrap().count(), 1);
    }
}

#[test]
fn attributes_dotnet_targets_separately_from_source_heuristics() {
    let temp = tempfile::tempdir().unwrap();
    let manifest = temp.path().join("app.csproj");
    fs::write(
        &manifest,
        r#"
        <Project><PropertyGroup>
        <TargetFramework>net10.0-windows</TargetFramework>
        <UseWPF Condition="'$(UseWindows)' == 'true'">true</UseWPF>
        <!-- <UseWindowsForms>true</UseWindowsForms> -->
        </PropertyGroup></Project>
    "#,
    )
    .unwrap();
    let src = temp.path().join("src");
    fs::create_dir(&src).unwrap();
    fs::write(
        src.join("main.cs"),
        r#"var config = Registry.CurrentUser; var path = @"D:\Data";"#,
    )
    .unwrap();

    let report = doctor::inspect(temp.path()).unwrap();
    assert!(!report.passed());
    for code in [
        "dotnet-windows-target",
        "dotnet-wpf",
        "windows-registry-reference",
        "windows-drive-path",
    ] {
        let finding = report.findings.iter().find(|f| f.code == code).unwrap();
        assert_eq!(finding.level, "warning");
        assert!(finding.suggestion.is_some());
    }
    assert!(!report.findings.iter().any(|f| f.code == "dotnet-winforms"));
    let direct = doctor::inspect(&manifest).unwrap();
    assert!(
        direct
            .findings
            .iter()
            .any(|f| f.code == "dotnet-windows-target")
    );
}

#[test]
fn distinguishes_portable_entry_candidates_from_validated_folders() {
    let temp = tempfile::tempdir().unwrap();
    let lua = temp.path().join("main.lua");
    fs::write(&lua, "error('not executed by the doctor')").unwrap();
    let report = doctor::inspect(&lua).unwrap();
    assert!(report.passed());
    assert!(report.coverage.iter().all(|row| row.state == "declared"));
    let project = doctor::inspect(temp.path()).unwrap();
    assert!(project.passed());
    assert!(project.coverage.iter().all(|row| row.state == "validated"));

    fs::write(&lua, "local =").unwrap();
    assert!(!doctor::inspect(&lua).unwrap().passed());
    assert!(!doctor::inspect(temp.path()).unwrap().passed());
    let wasm = temp.path().join("main.wasm");
    fs::write(
        &wasm,
        wat::parse_str(r#"(module (func (export "_start") unreachable))"#).unwrap(),
    )
    .unwrap();
    assert!(doctor::inspect(&wasm).unwrap().passed());
    assert!(!doctor::inspect(temp.path()).unwrap().passed());
    fs::write(&wasm, wat::parse_str("(module)").unwrap()).unwrap();
    assert!(!doctor::inspect(&wasm).unwrap().passed());
}

#[test]
fn partial_native_exports_report_all_six_targets() {
    let temp = tempfile::tempdir().unwrap();
    fs::create_dir(temp.path().join("linux-x64")).unwrap();
    fs::write(temp.path().join("linux-x64.entry"), "program\n").unwrap();
    let report = doctor::inspect(temp.path()).unwrap();
    assert!(!report.passed());
    assert_eq!(report.coverage.len(), 6);
    assert_eq!(
        report
            .coverage
            .iter()
            .filter(|row| row.state == "missing")
            .count(),
        5
    );
    assert!(
        report
            .findings
            .iter()
            .any(|finding| finding.message.contains("windows-arm64"))
    );
}
