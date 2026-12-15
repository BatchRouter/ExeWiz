//! Explicit SDK adapter. Package inspection and launch never enter this code.
use anyhow::{Context, Result, ensure};
use exewiz::{Recipe, Source, package};
use std::collections::BTreeMap;
use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::Command;

const TARGETS: [(&str, &str); 6] = [
    ("windows-x64", "win-x64"),
    ("windows-arm64", "win-arm64"),
    ("linux-x64", "linux-x64"),
    ("linux-arm64", "linux-arm64"),
    ("macos-x64", "osx-x64"),
    ("macos-arm64", "osx-arm64"),
];

#[derive(clap::Args)]
#[command(
    after_help = "Only build projects you trust. MSBuild can execute project code and restore dependencies.\nReview the generated recipe, sign the platform builds as appropriate, then use ewiz pack.\nThe generated Mac bundles are unsigned previews."
)]
pub(super) struct Project {
    /// Trusted C# application project. Requires the matching .NET SDK on PATH.
    project: PathBuf,
    /// New directory outside the project. Existing directories are never reused.
    #[arg(short, long)]
    output: PathBuf,
    /// Executable base name without .exe. Defaults to the project filename stem.
    #[arg(long)]
    assembly: Option<String>,
    /// Stable application ID such as org.example.hello.
    #[arg(long)]
    id: Option<String>,
    /// Package version and Mac bundle version. Does not change the project.
    #[arg(long, default_value = "1.0.0")]
    version: String,
    /// Prefer managed installation when opening the finished package.
    #[arg(long)]
    install: bool,
}

impl Project {
    fn recipe(&self) -> Result<Recipe> {
        ensure!(
            self.project.is_file()
                && self
                    .project
                    .extension()
                    .is_some_and(|s| s.eq_ignore_ascii_case("csproj")),
            "Choose a trusted .csproj application file"
        );
        let name = self
            .assembly
            .as_deref()
            .or_else(|| self.project.file_stem()?.to_str())
            .context("Specify the executable base name with --assembly")?;
        package::portable_path(name)?;
        ensure!(
            !name.contains('/') && !name.to_ascii_lowercase().ends_with(".exe"),
            "Use the assembly filename without directories or the .exe suffix"
        );
        let id = self.id.clone().unwrap_or_else(|| super::local_id(name));
        let mode = if self.install { "install" } else { "run" };
        package::validate_metadata(&id, name, &self.version, mode, None)?;
        let sources = TARGETS
            .iter()
            .map(|&(target, rid)| {
                let suffix = if rid.starts_with("win-") {
                    ".exe"
                } else if rid.starts_with("osx-") {
                    ".app"
                } else {
                    ""
                };
                Source {
                    target: target.into(),
                    root: target.into(),
                    entry: format!("{name}{suffix}"),
                }
            })
            .collect();
        Ok(Recipe {
            id,
            name: name.into(),
            version: self.version.clone(),
            mode: mode.into(),
            update: None,
            sources,
        })
    }

    pub(super) fn publish(self) -> Result<()> {
        let recipe = self.recipe()?;
        let project = self.project.canonicalize()?;
        let folder = project.parent().context("Missing project folder")?;
        let output = std::path::absolute(&self.output)?;
        let parent = output.parent().context("Choose a new publish folder")?;
        ensure!(
            !output.try_exists()?,
            "Output already exists. Choose a new publish folder."
        );
        // Check the nearest existing parent before creating even the intermediate directories.
        let ancestor = parent
            .ancestors()
            .find(|p| p.exists())
            .context("Missing output parent")?;
        ensure!(
            !ancestor.canonicalize()?.starts_with(folder),
            "Choose an output folder outside the project"
        );
        fs::create_dir_all(parent)?;
        ensure!(
            !parent.canonicalize()?.starts_with(folder),
            "Choose an output folder outside the project"
        );
        fs::create_dir(&output).context("Create a new publish folder")?;
        println!(
            "Running dotnet publish on {}. Build targets may execute project code.",
            self.project.display()
        );
        let mut checked = recipe.clone();
        for source in &mut checked.sources {
            source.root = output.join(&source.root);
            source.entry = stage_publish(
                &project,
                &source.target,
                &source.root,
                &recipe.name,
                &recipe,
            )?;
        }
        package::check(&checked).context("Check the six published builds")?;
        let file = output.join("recipe.json");
        fs::File::create_new(&file)?.write_all(&serde_json::to_vec_pretty(&recipe)?)?;
        println!(
            "Checked six builds. Review {} before packaging.",
            file.display()
        );
        println!(
            "Mac bundles are unsigned previews. Sign and test on target systems before distribution."
        );
        println!("ewiz pack \"{}\" -o App.ewz --test", file.display());
        Ok(())
    }
}

/// Publish one apphost without changing the project's working SDK or adding signing.
pub(super) fn stage_publish(
    project: &Path,
    target: &str,
    root: &Path,
    assembly: &str,
    recipe: &Recipe,
) -> Result<String> {
    package::portable_path(assembly)?;
    ensure!(
        !assembly.contains('/') && !assembly.to_ascii_lowercase().ends_with(".exe"),
        "Use an assembly filename without directories or the .exe suffix"
    );
    let rid = TARGETS
        .iter()
        .find(|(name, _)| *name == target)
        .map(|(_, rid)| *rid)
        .with_context(|| format!("Unsupported .NET target {target}"))?;
    let mac = rid.starts_with("osx-");
    let (entry, destination) = if mac {
        let entry = format!("{assembly}.app");
        let destination = root.join(&entry).join("Contents/MacOS");
        (entry, destination)
    } else {
        let entry = if rid.starts_with("win-") {
            format!("{assembly}.exe")
        } else {
            assembly.into()
        };
        (entry, root.to_owned())
    };
    let folder = project.parent().context("Missing project folder")?;
    println!("Publishing {target} ({rid})");
    let mut command = Command::new("dotnet");
    command
        .current_dir(folder)
        .arg("publish")
        .arg(Path::new(".").join(project.file_name().context("Missing project filename")?))
        .args(["-c", "Release", "-r", rid, "--self-contained", "true", "-o"])
        .arg(&destination);
    if mac {
        command.args([
            "-p:PublishSingleFile=true",
            "-p:IncludeNativeLibrariesForSelfExtract=true",
            "-p:DebugType=embedded",
        ]);
    }
    let status = command
        .status()
        .context("Start dotnet publish. Install the matching .NET SDK and check PATH")?;
    ensure!(
        status.success(),
        "dotnet publish failed for {rid} ({status}). Review the build log and retry in a fresh folder."
    );
    let executable = destination.join(if mac { assembly } else { &entry });
    ensure!(
        executable.is_file(),
        "Missing {}. Check the assembly name and the project's publish settings.",
        executable.display()
    );
    if mac {
        write_bundle(&root.join(&entry), assembly, recipe)?;
    }
    Ok(entry)
}

pub(super) fn write_bundle(bundle: &Path, executable: &str, recipe: &Recipe) -> Result<()> {
    let v = semver::Version::parse(&recipe.version)?;
    let numeric = format!("{}.{}.{}", v.major, v.minor, v.patch);
    let properties = BTreeMap::from([
        ("CFBundleName", recipe.name.as_str()),
        ("CFBundleDisplayName", &recipe.name),
        ("CFBundleIdentifier", &recipe.id),
        ("CFBundleExecutable", executable),
        ("CFBundlePackageType", "APPL"),
        ("CFBundleShortVersionString", &numeric),
        ("CFBundleVersion", "1"),
    ]);
    let file = fs::File::create_new(bundle.join("Contents/Info.plist"))?;
    plist::to_writer_xml(file, &properties).context("Write Mac bundle metadata")
}
