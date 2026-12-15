use super::*;
use crate::Source;

const MARKER_LIMIT: u64 = 512;

#[derive(Clone, Copy)]
struct Project {
    name: &'static str,
    dependency: &'static str,
    next: &'static str,
}

const DOTNET: Project = Project {
    name: "C# / .NET",
    dependency: "Building source requires the matching .NET SDK; native dependencies may require per-target tooling.",
    next: "Use ewiz stage PROJECT -o FOLDER or ewiz dotnet PROJECT -o FOLDER to prepare self-contained builds. Check the generated recipe.",
};
const RUST: Project = Project {
    name: "Rust",
    dependency: "Building from source requires Cargo, Rust targets and linkers for the release targets.",
    next: "Use ewiz stage PROJECT -o FOLDER for the current host build. Use CI or matching hosts for other releases and combine all six exports.",
};
const GO: Project = Project {
    name: "Go",
    dependency: "Building needs the Go toolchain. cgo projects can also need target C compilers, headers and libraries.",
    next: "Use ewiz stage PROJECT -o FOLDER. Cross-build pure Go when supported and provide prepared outputs for cgo targets.",
};
const CPP: Project = Project {
    name: "C/C++",
    dependency: "Native projects need a toolchain, SDK and runtime libraries for each selected target.",
    next: "For CMake projects use ewiz stage PROJECT -o FOLDER, then combine staged exports. Bundle the dependencies your app needs.",
};
const PYTHON: Project = Project {
    name: "Python",
    dependency: "The host adapter needs PyInstaller and the project's Python dependencies for each target.",
    next: "Use ewiz stage PROJECT -o FOLDER on each target, or supply your own standalone exports.",
};
const NODE: Project = Project {
    name: "Node / JavaScript",
    dependency: "Build tooling and packages are determined by the project. A desktop export may depend on a Node runtime or native add-ons.",
    next: "If this is a web app, make an offline browser export and check its index.html. For desktop software export each target and add its entry.",
};
const JAVA: Project = Project {
    name: "Java",
    dependency: "The host adapter needs a JDK with jpackage. Source builds also need the project's Maven or Gradle setup.",
    next: "Use ewiz stage PROJECT -o FOLDER on each target, or supply your own Java app images.",
};
const GODOT: Project = Project {
    name: "Godot",
    dependency: "The editor needs export templates and release presets matching each OS and CPU. Native extensions may need extra binaries.",
    next: "Stage desktop exports using the ExeWiz Godot add-on or prepare release folders and entry markers.",
};
const UNITY: Project = Project {
    name: "Unity",
    dependency: "Each desktop target needs the matching Unity Player build support and compatible plug-ins.",
    next: "Use the ExeWiz Unity editor integration to stage each supported player, or supply existing native exports.",
};
const WAT: Project = Project {
    name: "WebAssembly text",
    dependency: "A WASI module needs a compiled WebAssembly binary and compatible Preview 1 imports.",
    next: "Convert the source with ewiz wasm and use the resulting .wasm file as the ExeWiz entry.",
};

pub(super) fn directory(path: &Path) -> Result<Report> {
    let recipe = path.join("recipe.json");
    if regular(&recipe) {
        return load_recipe(&recipe);
    }

    if NATIVE_TARGETS
        .iter()
        .any(|target| regular(&path.join(format!("{target}.entry"))) || path.join(target).is_dir())
    {
        return Ok(staged(path));
    }
    if regular(&path.join("project.godot")) {
        return Ok(language_report(path, "project", GODOT));
    }
    if regular(&path.join("ProjectSettings").join("ProjectVersion.txt"))
        && path.join("Assets").is_dir()
    {
        return Ok(language_report(path, "project", UNITY));
    }

    let markers = fs::read_dir(path)?
        .take(1001)
        .collect::<std::io::Result<Vec<_>>>()?;
    let mut projects = Vec::new();
    if markers
        .iter()
        .any(|entry| extension(&entry.path(), "csproj") && regular(&entry.path()))
    {
        projects.push(DOTNET);
    }
    for (names, language) in [
        (&["Cargo.toml"][..], RUST),
        (&["go.mod"][..], GO),
        (&["CMakeLists.txt"][..], CPP),
        (&["package.json"][..], NODE),
        (
            &["pyproject.toml", "main.py", "requirements.txt"][..],
            PYTHON,
        ),
        (&["pom.xml", "build.gradle", "build.gradle.kts"][..], JAVA),
    ] {
        if names.iter().any(|name| regular(&path.join(name))) {
            projects.push(language);
        }
    }

    // An explicit root entry is portable only when known build manifests are absent.
    // Node's dist/index.html is an explicit export and is checked independently.
    if projects.is_empty() || (projects.len() == 1 && projects[0].name == NODE.name) {
        let paths = [
            ("web", path.join("index.html")),
            ("web", path.join("dist").join("index.html")),
            ("lua", path.join("main.lua")),
            ("wasi", path.join("main.wasm")),
        ];
        let entries: Vec<_> = paths
            .iter()
            .filter(|(target, entry)| {
                regular(entry)
                    && (projects.is_empty()
                        || (*target == "web" && entry.starts_with(path.join("dist"))))
            })
            .collect();
        if let [(target, entry)] = entries.as_slice() {
            let parent = entry.parent().context("Entry has no parent directory")?;
            let name = entry
                .file_name()
                .and_then(|name| name.to_str())
                .context("Entry does not have a UTF-8 name")?;
            return Ok(review_recipe(
                path,
                &draft(vec![Source {
                    target: (*target).to_owned(),
                    root: parent.to_owned(),
                    entry: name.to_owned(),
                }]),
                "portable project",
            ));
        }
        if entries.len() > 1 {
            let mut report = Report::new(path, "project");
            report.finding(
                "error",
                "choose-entry",
                "Several possible portable entries were found.",
                Some(
                    "Select a specific file or create a recipe with the intended entry.".to_owned(),
                ),
            );
            return Ok(report);
        }
    }

    let mut report = Report::new(path, "project");
    if markers.len() > 1000 {
        report.finding(
            "warning",
            "scan-limit",
            "Project scan stopped after 1,000 top-level items.",
            Some("Select the project manifest or a clean release folder directly.".to_owned()),
        );
    }
    if let Some(first) = projects.first() {
        report.project = Some(if projects.len() == 1 {
            first.name
        } else {
            "Mixed project"
        });
        for language in projects {
            dependency(&mut report, language);
        }
        dependencies::project(path, &mut report);
    } else {
        report.finding(
            "error",
            "unknown",
            "No recognized project, export, package or recipe was found.",
            Some(
                "Choose a folder with a local entry or point Doctor at the generated recipe."
                    .to_owned(),
            ),
        );
    }
    Ok(report)
}

pub(super) fn file(path: &Path) -> Result<Report> {
    let mut report = Report::new(path, "source file");
    if extension(path, "lua") || extension(path, "wasm") || extension(path, "html") {
        let target = if extension(path, "lua") {
            "lua"
        } else if extension(path, "wasm") {
            "wasi"
        } else {
            "web"
        };
        let targets = vec![target.to_owned()];
        report.cover(&targets, false);
        let validation = if target == "web" {
            (|| {
                ensure!(fs::metadata(path)?.len() > 0, "The HTML file is empty");
                Ok(())
            })()
        } else {
            crate::verify_portable(target, path)
        };
        match validation {
            Ok(()) => report.finding("info", "portable-entry", format!("Found a candidate {target} entry. The containing folder and assets still need a packaging check."), Some("Choose it as the entry in a clean source folder or check an ExeWiz recipe.".to_owned())),
            Err(error) => report.finding("error", "portable-entry", format!("Could not validate {target} entry. {error:#}"), Some("Choose nonempty local HTML, a valid UTF-8 Lua script, or a WASI Preview 1 command module.".to_owned())),
        }
        report.readiness(&targets);
        return Ok(report);
    }

    let language = if extension(path, "cs") || extension(path, "csproj") {
        Some(DOTNET)
    } else if extension(path, "rs") || named(path, "Cargo.toml") {
        Some(RUST)
    } else if extension(path, "go") || named(path, "go.mod") {
        Some(GO)
    } else if name_is(path, &["CMakeLists.txt"]) || ext_is(path, &["c", "cc", "cpp", "cxx"]) {
        Some(CPP)
    } else if ext_is(path, &["py", "pyw"]) || name_is(path, &["pyproject.toml", "requirements.txt"])
    {
        Some(PYTHON)
    } else if ext_is(path, &["java", "jar"])
        || name_is(path, &["pom.xml", "build.gradle", "build.gradle.kts"])
    {
        Some(JAVA)
    } else if ext_is(path, &["js", "ts", "mjs", "cjs"]) || named(path, "package.json") {
        Some(NODE)
    } else if extension(path, "wat") {
        Some(WAT)
    } else if named(path, "project.godot") {
        Some(GODOT)
    } else {
        None
    };
    if let Some(language) = language {
        return Ok(language_report(path, "source file", language));
    } else {
        report.finding("error", "unsupported-file", "A standalone file of this type cannot supply a complete desktop release.", Some("Supply a portable entry, a project manifest, a populated native recipe or an ExeWiz package.".to_owned()));
    }
    Ok(report)
}

fn staged(path: &Path) -> Report {
    let mut problems = Vec::new();
    let mut sources = Vec::new();
    for target in NATIVE_TARGETS {
        let marker = path.join(format!("{target}.entry"));
        let root = path.join(target);
        if regular(&marker) {
            match bounded_read(&marker, MARKER_LIMIT)
                .and_then(|bytes| Ok(String::from_utf8(bytes)?))
            {
                Ok(entry) => sources.push(Source {
                    target: target.to_owned(),
                    root,
                    entry: entry.trim().to_owned(),
                }),
                Err(error) => problems.push(format!("{target}.entry could not be read. {error:#}")),
            }
        } else if root.is_dir() {
            problems.push(format!(
                "Add {target}.entry with the relative launch path for {target}."
            ));
        }
    }
    let mut report = review_recipe(path, &draft(sources), "native export");
    for problem in problems {
        report.finding("error", "entry-marker", problem, None);
    }
    report
}

fn draft(sources: Vec<Source>) -> Recipe {
    Recipe {
        id: "org.exewiz.doctor".to_owned(),
        name: "Compatibility check".to_owned(),
        version: "1.0.0".to_owned(),
        mode: "run".to_owned(),
        update: None,
        sources,
    }
}

fn dependency(report: &mut Report, language: Project) {
    report.finding(
        "error",
        "build-required",
        format!(
            "{} project found. A verified release export is still needed.",
            language.name
        ),
        Some(language.next.to_owned()),
    );
    report.finding("info", "build-dependency", language.dependency, None);
}

fn language_report(path: &Path, kind: &'static str, language: Project) -> Report {
    let mut report = Report::new(path, kind);
    report.project = Some(language.name);
    dependency(&mut report, language);
    if path.is_dir() {
        dependencies::project(path, &mut report);
    } else {
        dependencies::file(path, &mut report);
    }
    report
}

fn name_is(path: &Path, names: &[&str]) -> bool {
    names.iter().any(|name| named(path, name))
}

fn ext_is(path: &Path, extensions: &[&str]) -> bool {
    extensions.iter().any(|ext| extension(path, ext))
}

fn regular(path: &Path) -> bool {
    fs::symlink_metadata(path).is_ok_and(|metadata| metadata.file_type().is_file())
}
