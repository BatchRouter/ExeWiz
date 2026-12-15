//! Explicit builds of trusted projects. Inspection and launch do not invoke build tools.

mod detect;
mod native;

use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};

use anyhow::{Context, Result, bail, ensure};
use exewiz::{Recipe, Source, package as format};

use self::detect::{Kind, Project};
use super::{Compression, local_id, package, recipe_at};

const NATIVE_TARGETS: [&str; 6] = format::NATIVE_TARGETS;

#[derive(clap::Args)]
#[command(
    after_help = "Build systems can execute project code and restore dependencies. Only build projects you trust."
)]
pub(super) struct Build {
    /// Build a project, package a recipe, or combine a directory of staged exports.
    #[arg(default_value = ".")]
    project: PathBuf,
    /// New package path. Defaults to NAME-VERSION.ewz.
    #[arg(short, long)]
    output: Option<PathBuf>,
    /// Native builds always require all six targets. This flag states that intent explicitly.
    #[arg(long = "universal")]
    _universal: bool,
    /// Prefer managed installation when opening the package.
    #[arg(long)]
    install: bool,
    /// Sign with the local publisher key.
    #[arg(long)]
    sign: bool,
    /// Verify and stage all packaged targets after building.
    #[arg(long)]
    test: bool,
    /// Choose a compressor. Older launchers can open standard packages.
    #[arg(long, value_enum, default_value_t = Compression::Standard)]
    compression: Compression,
    /// Stable application ID.
    #[arg(long)]
    id: Option<String>,
    /// Name displayed to users.
    #[arg(long)]
    name: Option<String>,
    /// Semantic version.
    #[arg(long)]
    version: Option<String>,
}

#[derive(clap::Args)]
#[command(
    after_help = "Only build trusted projects. Combine staged exports for all targets with ewiz build."
)]
pub(super) struct Stage {
    /// The project to build for one target.
    #[arg(default_value = ".")]
    project: PathBuf,
    /// Export root. Writes a target directory and matching .entry file.
    #[arg(short, long)]
    output: PathBuf,
    /// Target to build. Defaults to this machine or the project's portable target.
    #[arg(long)]
    target: Option<String>,
}

impl Build {
    pub(super) fn run(self) -> Result<()> {
        let project = Project::detect(&self.project)?;
        let scratch = tempfile::Builder::new().prefix("exewiz-build-").tempdir()?;
        let mut recipe = match &project.kind {
            Kind::Recipe(path) => recipe_at(path)?,
            _ => Recipe {
                id: local_id(&project.name),
                name: project.name.clone(),
                version: "1.0.0".into(),
                mode: "run".into(),
                update: None,
                sources: vec![],
            },
        };
        if let Some(name) = self.name {
            recipe.name = name;
            if !matches!(project.kind, Kind::Recipe(_)) {
                recipe.id = local_id(&recipe.name);
            }
        }
        if let Some(id) = self.id {
            recipe.id = id;
        }
        if let Some(version) = self.version {
            recipe.version = version;
        }
        if self.install {
            recipe.mode = "install".into();
        }
        format::validate_metadata(
            &recipe.id,
            &recipe.name,
            &recipe.version,
            &recipe.mode,
            recipe.update.as_deref(),
        )?;
        if let Some(output) = &self.output {
            check_output(output)?;
        }
        ensure!(
            !recipe.sources.is_empty() || !matches!(project.kind, Kind::Recipe(_)),
            "A release recipe must declare at least one source"
        );
        if recipe.sources.is_empty() {
            recipe.sources = prepare_release(&project, &tool_path(scratch.path()), &recipe)?;
        }
        let output = match self.output {
            Some(output) => output,
            None => default_output(&recipe)?,
        };
        check_output(&output)?;
        package(
            recipe,
            output,
            self.sign,
            self.test,
            self.compression,
            false,
        )
    }
}

fn default_output(recipe: &Recipe) -> Result<PathBuf> {
    let name = format!("{}-{}.ewz", safe_stem(&recipe.name), recipe.version);
    let mut folder = std::env::current_dir()?.canonicalize()?;
    for source in &recipe.sources {
        let root = source.root.canonicalize()?;
        if folder.starts_with(&root) {
            folder = root
                .parent()
                .context("Specify a package path outside the source folders")?
                .to_owned();
        }
    }
    Ok(folder.join(name))
}

fn check_output(output: &Path) -> Result<()> {
    ensure!(
        format::is_package(output),
        "Package output must end in .ewz or .ewiz"
    );
    ensure!(
        !output.try_exists()?,
        "Output already exists. Use a new package filename."
    );
    let parent = output
        .parent()
        .filter(|path| !path.as_os_str().is_empty())
        .unwrap_or_else(|| Path::new("."));
    ensure!(
        parent.is_dir(),
        "Create the package output folder first: {}",
        parent.display()
    );
    Ok(())
}

impl Stage {
    pub(super) fn run(self) -> Result<()> {
        let entry = if let Some(target) = self.target {
            stage_project(&self.project, &self.output, Some(&target))?
        } else {
            stage_host(&self.project, &self.output)?
        };
        println!("Staged {} at {}", entry.target, entry.path.display());
        Ok(())
    }
}

/// Stage one trusted project for local use. Keep the export directory alive until the app exits.
pub(super) fn stage_host(project: &Path, destination: &Path) -> Result<exewiz::Entry> {
    stage_project(project, destination, None)
}

fn stage_project(
    project: &Path,
    destination: &Path,
    target: Option<&str>,
) -> Result<exewiz::Entry> {
    let project = Project::detect(project)?;
    let target = match target {
        Some(target) => {
            ensure!(known_target(target), "Unknown stage target: {target}");
            target.to_owned()
        }
        None => project.stage_target()?,
    };
    let scratch = tempfile::Builder::new().prefix("exewiz-stage-").tempdir()?;
    let recipe = Recipe {
        id: local_id(&project.name),
        name: project.name.clone(),
        version: "1.0.0".into(),
        mode: "run".into(),
        update: None,
        sources: vec![],
    };
    let source = prepare_target(&project, &target, &tool_path(scratch.path()), &recipe)?;
    format::check_source(&source).context("Verify the staged target")?;
    let entry = export(&source, destination)?;
    Ok(exewiz::Entry {
        path: entry,
        target,
    })
}

fn prepare_release(project: &Project, scratch: &Path, recipe: &Recipe) -> Result<Vec<Source>> {
    if let Kind::Exports(root) = &project.kind {
        return detect::exports(root);
    }
    if let Some(target) = project.portable_target() {
        return Ok(vec![prepare_target(project, target, scratch, recipe)?]);
    }
    ensure!(
        matches!(project.kind, Kind::Dotnet(_) | Kind::Go(_) | Kind::Cargo(_)),
        "This native project needs per-platform builds. Run ewiz stage PROJECT -o FOLDER on each target, then ewiz build FOLDER."
    );
    let mut builds = Vec::new();
    for target in NATIVE_TARGETS {
        let source = prepare_target(project, target, scratch, recipe).with_context(|| {
                format!("Build {target}. If the project needs platform tools, stage each target on a suitable host and combine the exports.")
            })?;
        format::check_source(&source)
            .with_context(|| format!("Verify the built {target} payload"))?;
        builds.push(source);
    }
    Ok(builds)
}

fn prepare_target(
    project: &Project,
    target: &str,
    scratch: &Path,
    recipe: &Recipe,
) -> Result<Source> {
    match &project.kind {
        Kind::Recipe(path) => {
            let recipe = recipe_at(path)?;
            let mut matching = recipe
                .sources
                .into_iter()
                .filter(|source| source.target == target);
            let source = matching
                .next()
                .with_context(|| format!("Recipe has no {target} build"))?;
            ensure!(matching.next().is_none(), "Recipe repeats {target}");
            Ok(source)
        }
        Kind::Exports(root) => {
            let sources = detect::exports(root)?;
            sources
                .into_iter()
                .find(|source| source.target == target)
                .with_context(|| format!("Export has no {target} build"))
        }
        Kind::WebFolder(root) => match_source(target, "web", root.clone(), "index.html".into()),
        Kind::PortableFile(path, kind) => {
            ensure!(target == *kind, "This project uses the {kind} target");
            let root = scratch.join("payload");
            fs::create_dir_all(&root)?;
            let entry = path
                .file_name()
                .and_then(|name| name.to_str())
                .context("Non-UTF-8 entry name")?;
            format::portable_path(entry)?;
            if path
                .extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("wat"))
            {
                let filename = Path::new(entry).with_extension("wasm");
                crate::creator::assemble(path, &root.join(&filename))?;
                match_source(
                    target,
                    kind,
                    root,
                    filename.to_str().context("Non-UTF-8 Wasm filename")?.into(),
                )
            } else {
                fs::copy(path, root.join(entry))?;
                match_source(target, kind, root, entry.into())
            }
        }
        Kind::Node(root) => {
            ensure!(
                target == "web",
                "The Node adapter builds static web apps. Stage a native Node desktop export separately."
            );
            native::node(root)
        }
        _ => native::build(project, target, scratch, recipe),
    }
}

fn match_source(target: &str, expected: &str, root: PathBuf, entry: String) -> Result<Source> {
    ensure!(
        target == expected,
        "This project uses the {expected} target"
    );
    Ok(Source {
        target: target.into(),
        root,
        entry,
    })
}

fn export(source: &Source, root: &Path) -> Result<PathBuf> {
    format::portable_path(&source.entry)?;
    let root = std::path::absolute(root)?;
    let parent = root
        .ancestors()
        .find(|path| path.is_dir())
        .context("No existing export ancestor")?;
    check_export_location(&source.root, parent)?;
    fs::create_dir_all(&root)?;
    let root = root.canonicalize()?;
    check_export_location(&source.root, &root)?;
    let target = root.join(&source.target);
    let marker = root.join(format!("{}.entry", source.target));
    ensure!(
        !marker.try_exists()?,
        "{} already has a stage entry. Use a fresh target folder.",
        source.target
    );
    let mut temporary = tempfile::NamedTempFile::new_in(&root)?;
    writeln!(temporary, "{}", source.entry)?;
    fs::create_dir(&target).with_context(|| format!("Create fresh export {}", target.display()))?;
    let save = || -> Result<()> {
        copy_tree(&source.root, &target, 0)?;
        ensure!(
            target.join(&source.entry).exists(),
            "The declared entry is missing"
        );
        temporary
            .persist_noclobber(marker)
            .context("Write the staged entry")?;
        Ok(())
    };
    if let Err(error) = save() {
        let _ = fs::remove_dir_all(&target);
        return Err(error);
    }
    Ok(target.join(&source.entry))
}

fn check_export_location(source: &Path, destination: &Path) -> Result<()> {
    ensure!(
        !destination
            .canonicalize()?
            .starts_with(source.canonicalize()?),
        "Choose a stage output outside the source folder"
    );
    Ok(())
}

pub(super) fn host_target() -> Result<String> {
    let arch = match std::env::consts::ARCH {
        "x86_64" => "x64",
        "aarch64" => "arm64",
        other => bail!("Unsupported host CPU {other}"),
    };
    let name = format!("{}-{arch}", std::env::consts::OS);
    ensure!(
        NATIVE_TARGETS.contains(&name.as_str()),
        "Unsupported host {name}"
    );
    Ok(name)
}

fn known_target(target: &str) -> bool {
    NATIVE_TARGETS.contains(&target) || format::is_portable_target(target)
}

fn safe_stem(name: &str) -> String {
    let output: String = name
        .chars()
        .filter(char::is_ascii_alphanumeric)
        .take(64)
        .collect();
    if output.is_empty() {
        "App".into()
    } else {
        output
    }
}

fn copy_tree(from: &Path, to: &Path, depth: usize) -> Result<()> {
    ensure!(depth <= 32, "Export exceeds the directory depth limit");
    let metadata = fs::symlink_metadata(from)?;
    ensure!(
        metadata.is_dir() && !linked(&metadata),
        "Expected a regular directory: {}",
        from.display()
    );
    for entry in fs::read_dir(from)? {
        let entry = entry?;
        let metadata = fs::symlink_metadata(entry.path())?;
        let destination = to.join(entry.file_name());
        ensure!(
            !linked(&metadata),
            "Export contains a link: {}",
            entry.path().display()
        );
        if metadata.is_dir() {
            fs::create_dir(&destination)?;
            copy_tree(&entry.path(), &destination, depth + 1)?;
        } else if metadata.is_file() {
            fs::copy(entry.path(), destination)?;
        } else {
            bail!("Export contains a special file: {}", entry.path().display());
        }
    }
    Ok(())
}

fn linked(metadata: &fs::Metadata) -> bool {
    let symlink = metadata.file_type().is_symlink();
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        symlink || metadata.file_attributes() & 0x400 != 0
    }
    #[cfg(not(windows))]
    symlink
}

// Many Windows compiler front ends cannot consume Win32 extended path prefixes.
// Retain the canonical identity for comparisons, and use conventional drive or
// UNC paths at tool boundaries.
fn tool_path(path: &Path) -> PathBuf {
    #[cfg(windows)]
    {
        use std::ffi::OsString;
        use std::os::windows::ffi::{OsStrExt, OsStringExt};
        let path_units: Vec<u16> = path.as_os_str().encode_wide().collect();
        let ascii = |value: &str| value.encode_utf16().collect::<Vec<_>>();
        if let Some(tail) = path_units.strip_prefix(ascii(r"\\?\UNC\").as_slice()) {
            let mut network = ascii(r"\\");
            network.extend_from_slice(tail);
            return OsString::from_wide(&network).into();
        }
        if let Some(tail) = path_units.strip_prefix(ascii(r"\\?\").as_slice())
            && matches!(tail, [drive, colon, slash, ..] if
                (*drive as u8).is_ascii_alphabetic() && *drive <= 127
                    && *colon == u16::from(b':') && *slash == u16::from(b'\\'))
        {
            return OsString::from_wide(tail).into();
        }
    }
    path.to_owned()
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;

    #[test]
    fn compiler_paths_preserve_drive_and_share_identity() {
        assert_eq!(
            tool_path(Path::new(r"\\?\D:\source dir\file")),
            Path::new(r"D:\source dir\file")
        );
        assert_eq!(
            tool_path(Path::new(r"\\?\UNC\server\share\file")),
            Path::new(r"\\server\share\file")
        );
        assert_eq!(
            tool_path(Path::new(r"\\?\Volume{xyz}\file")),
            Path::new(r"\\?\Volume{xyz}\file")
        );
    }
}

fn read_small(path: &Path, limit: u64) -> Result<String> {
    use std::io::Read;
    let metadata = fs::symlink_metadata(path)?;
    ensure!(
        metadata.is_file() && !linked(&metadata),
        "Expected a regular file: {}",
        path.display()
    );
    let mut file = fs::File::open(path)?.take(limit + 1);
    let mut text = String::new();
    file.read_to_string(&mut text)?;
    ensure!(
        text.len() as u64 <= limit,
        "{} exceeds {limit} bytes",
        path.display()
    );
    Ok(text)
}
