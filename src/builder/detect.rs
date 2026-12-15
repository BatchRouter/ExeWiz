use std::fs;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, bail, ensure};
use exewiz::{Source, package as format};

use super::{host_target, known_target, linked, read_small, recipe_at, tool_path};

pub(super) struct Project {
    pub(super) name: String,
    pub(super) kind: Kind,
}

pub(super) enum Kind {
    Recipe(PathBuf),
    Exports(PathBuf),
    WebFolder(PathBuf),
    PortableFile(PathBuf, &'static str),
    Dotnet(PathBuf),
    Cargo(PathBuf),
    Go(PathBuf),
    Cmake(PathBuf),
    Node(PathBuf),
    Python(PathBuf),
    Java(PathBuf),
}

impl Project {
    pub(super) fn detect(path: &Path) -> Result<Self> {
        let metadata = fs::symlink_metadata(path)
            .with_context(|| format!("Cannot open project {}", path.display()))?;
        ensure!(!linked(&metadata), "Choose a regular project path");
        let path = tool_path(&path.canonicalize()?);
        let kind = if metadata.is_file() {
            match extension(&path).as_str() {
                "json" if path.file_name().and_then(|n| n.to_str()) != Some("package.json") => {
                    Kind::Recipe(path.clone())
                }
                "csproj" => Kind::Dotnet(path.clone()),
                "lua" => Kind::PortableFile(path.clone(), "lua"),
                "wasm" | "wat" => Kind::PortableFile(path.clone(), "wasi"),
                "html" => Kind::PortableFile(path.clone(), "web"),
                "jar" => Kind::Java(path.clone()),
                "py" => Kind::Python(path.clone()),
                _ => detect_named_manifest(&path).context("Unsupported project file. Choose a recipe, source project, packaged entry or export folder")?,
            }
        } else if metadata.is_dir() {
            detect_folder(&path)?
        } else {
            bail!("Project must be a regular file or directory");
        };
        let default_path = match &kind {
            Kind::Dotnet(file) => file,
            _ => &path,
        };
        let name = if metadata.is_dir() && !matches!(kind, Kind::Dotnet(_)) {
            default_path.file_name()
        } else {
            default_path.file_stem()
        }
        .and_then(|part| part.to_str())
        .filter(|part| !part.trim().is_empty())
        .unwrap_or("App")
        .to_owned();
        Ok(Self { name, kind })
    }

    pub(super) fn portable_target(&self) -> Option<&'static str> {
        match self.kind {
            Kind::PortableFile(_, target) => Some(target),
            Kind::WebFolder(_) | Kind::Node(_) => Some("web"),
            _ => None,
        }
    }

    pub(super) fn stage_target(&self) -> Result<String> {
        if let Some(target) = self.portable_target() {
            return Ok(target.into());
        }
        let targets = match &self.kind {
            Kind::Recipe(path) => recipe_at(path)?.sources,
            Kind::Exports(path) => exports(path)?,
            _ => vec![],
        };
        if let [source] = targets.as_slice()
            && format::is_portable_target(&source.target)
        {
            return Ok(source.target.clone());
        }
        host_target()
    }
}

fn detect_named_manifest(path: &Path) -> Result<Kind> {
    let dir = path
        .parent()
        .context("Project path has no parent")?
        .to_owned();
    match path.file_name().and_then(|name| name.to_str()) {
        Some("Cargo.toml") => Ok(Kind::Cargo(path.to_owned())),
        Some("go.mod") => Ok(Kind::Go(dir)),
        Some("CMakeLists.txt") => Ok(Kind::Cmake(dir)),
        Some("package.json") => Ok(Kind::Node(dir)),
        Some("pom.xml" | "build.gradle" | "build.gradle.kts") => Ok(Kind::Java(dir)),
        Some("pyproject.toml") => Ok(Kind::Python(dir.join("main.py"))),
        _ => bail!("Unknown project manifest"),
    }
}

fn detect_folder(root: &Path) -> Result<Kind> {
    let recipe = root.join("recipe.json");
    if recipe.is_file() {
        return Ok(Kind::Recipe(recipe));
    }
    let names = fs::read_dir(root)?.collect::<Result<Vec<_>, _>>()?;
    if names.iter().any(|entry| {
        entry
            .file_name()
            .to_str()
            .and_then(|name| name.strip_suffix(".entry"))
            .is_some_and(known_target)
    }) {
        return Ok(Kind::Exports(root.to_owned()));
    }
    let csprojs: Vec<_> = names
        .iter()
        .filter(|entry| extension(&entry.path()) == "csproj")
        .collect();
    ensure!(
        csprojs.len() <= 1,
        "Several .csproj files found. Pass the application .csproj explicitly."
    );
    let mut found = Vec::new();
    if let Some(file) = csprojs.first() {
        found.push(Kind::Dotnet(file.path()));
    }
    for name in [
        "Cargo.toml",
        "go.mod",
        "CMakeLists.txt",
        "package.json",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
    ] {
        let path = root.join(name);
        if path.is_file() {
            found.push(detect_named_manifest(&path)?);
        }
    }
    if root.join("main.py").is_file() || root.join("pyproject.toml").is_file() {
        found.push(Kind::Python(root.join("main.py")));
    }
    ensure!(
        found.len() <= 1,
        "Several build systems found. Pass the intended project manifest or a staged export folder."
    );
    if let Some(kind) = found.pop() {
        return Ok(kind);
    }
    if root.join("index.html").is_file() {
        return Ok(Kind::WebFolder(root.to_owned()));
    }
    for (name, kind) in [("main.lua", "lua"), ("main.wasm", "wasi")] {
        let path = root.join(name);
        if path.is_file() {
            found.push(Kind::PortableFile(path, kind));
        }
    }
    ensure!(
        found.len() <= 1,
        "Several portable entry files found. Pass the intended file."
    );
    found.pop().with_context(|| format!("No supported project found in {}. Supply a recipe, manifest, portable file, or staged exports.", root.display()))
}

pub(super) fn exports(root: &Path) -> Result<Vec<Source>> {
    let mut result = Vec::new();
    for target in format::NATIVE_TARGETS
        .into_iter()
        .chain(format::PORTABLE_TARGETS)
    {
        let marker = root.join(format!("{target}.entry"));
        if !marker.try_exists()? {
            continue;
        }
        let entry = read_small(&marker, 1024)?;
        let entry = entry.trim_end_matches(['\r', '\n']);
        ensure!(
            entry.lines().count() == 1,
            "Expected one entry in {}",
            marker.display()
        );
        format::portable_path(entry)?;
        result.push(Source {
            target: target.to_owned(),
            root: root.join(target),
            entry: entry.to_owned(),
        });
    }
    ensure!(
        !result.is_empty(),
        "No staged builds found in {}",
        root.display()
    );
    Ok(result)
}

fn extension(path: &Path) -> String {
    path.extension()
        .and_then(|value| value.to_str())
        .unwrap_or_default()
        .to_ascii_lowercase()
}
