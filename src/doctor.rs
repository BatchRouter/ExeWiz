//! Read-only compatibility checks for ExeWiz publishers.

mod dependencies;
mod project;

use anyhow::{Context, Result, ensure};
use serde::Serialize;
use std::fmt;
use std::fs::{self, File};
use std::io::Read;
use std::path::{Path, PathBuf};

use crate::{Recipe, package};

const RECIPE_LIMIT: u64 = 1024 * 1024;
const NATIVE_TARGETS: [&str; 6] = package::NATIVE_TARGETS;

/// Checked coverage describes archive integrity and static entry validation.
/// A report cannot substitute for executing the release on the target system.
#[derive(Clone, Debug, Serialize)]
pub struct Report {
    pub input: PathBuf,
    pub kind: &'static str,
    pub project: Option<&'static str>,
    pub coverage: Vec<Coverage>,
    pub findings: Vec<Finding>,
}

#[derive(Clone, Debug, Serialize)]
pub struct Coverage {
    pub target: &'static str,
    /// Validated, declared, missing, or unverified.
    pub state: &'static str,
}

#[derive(Clone, Debug, Serialize)]
pub struct Finding {
    pub level: &'static str,
    pub code: &'static str,
    pub message: String,
    pub suggestion: Option<String>,
}

impl Report {
    fn new(input: &Path, kind: &'static str) -> Self {
        Self {
            input: input.to_owned(),
            kind,
            project: None,
            coverage: NATIVE_TARGETS
                .into_iter()
                .map(|target| Coverage {
                    target,
                    state: "unverified",
                })
                .collect(),
            findings: Vec::new(),
        }
    }

    pub fn passed(&self) -> bool {
        !self.findings.iter().any(|finding| finding.level == "error")
    }

    fn finding(
        &mut self,
        level: &'static str,
        code: &'static str,
        message: impl Into<String>,
        suggestion: impl Into<Option<String>>,
    ) {
        self.findings.push(Finding {
            level,
            code,
            message: message.into(),
            suggestion: suggestion.into(),
        });
    }

    fn cover(&mut self, targets: &[String], validated: bool) {
        let portable = matches!(targets, [target] if package::is_portable_target(target));
        for row in &mut self.coverage {
            row.state = if portable || targets.iter().any(|target| target == row.target) {
                if validated { "validated" } else { "declared" }
            } else {
                "missing"
            };
        }
    }

    fn readiness(&mut self, targets: &[String]) {
        match targets.iter().find(|t| package::is_portable_target(t)).map(String::as_str) {
            Some("web") => self.finding("warning", "browser-runtime", "The default browser opens the local HTML entry.", Some("Test the entry offline. Local file restrictions can affect fetch, JavaScript modules and service workers.".to_owned())),
            Some("lua") => self.finding("warning", "lua-runtime", "Use the Lua APIs provided by the ExeWiz runtime.", Some("Test syntax, runtime modules and asset access in ExeWiz. Native extensions and arbitrary OS APIs are outside the portable contract.".to_owned())),
            Some("wasi") => self.finding("warning", "wasi-runtime", "The runtime expects a WASI Preview 1 command module.", Some("Check imports and entry exports with the target toolchain, then test actual execution and available capabilities in ExeWiz.".to_owned())),
            _ => {
                self.finding("warning", "windows-runtime", "Windows builds can depend on extra DLLs or redistributables.", Some("Sign release binaries, then test x64 and ARM64 on clean Windows accounts and check native trust prompts.".to_owned()));
                self.finding("warning", "linux-runtime", "ELF headers do not describe the distro and library versions the app needs.", Some("Bundle permitted runtime assets and test each intended distro and display server.".to_owned()));
                self.finding("warning", "macos-runtime", "Mac builds require a working .app bundle for each CPU target.", Some("Verify code signing and notarization for web distribution, then open a downloaded copy on each supported Mac.".to_owned()));
            }
        }
    }
}

impl fmt::Display for Report {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        writeln!(
            out,
            "{} · {} · {}",
            if self.passed() {
                "PASS"
            } else {
                "ACTION NEEDED"
            },
            self.kind,
            safe(&self.input.display().to_string())
        )?;
        if let Some(project) = self.project {
            writeln!(out, "Project · {project}")?;
        }
        for row in &self.coverage {
            writeln!(out, "  {:<17} {}", row.target, row.state)?;
        }
        for finding in &self.findings {
            writeln!(
                out,
                "{} · {} · {}",
                finding.level,
                finding.code,
                safe(&finding.message)
            )?;
            if let Some(suggestion) = &finding.suggestion {
                writeln!(out, "  {}", safe(suggestion))?;
            }
        }
        write!(
            out,
            "Static checks only. Run release tests on each intended OS."
        )
    }
}

fn safe(value: &str) -> String {
    value
        .chars()
        .map(|c| {
            if c.is_control() && c != '\n'
                || matches!(c, '\u{202a}'..='\u{202e}' | '\u{2066}'..='\u{2069}')
            {
                '�'
            } else {
                c
            }
        })
        .collect()
}

/// Review an already-loaded recipe. Its source directories should be resolved
/// against the recipe's own parent before calling this function.
pub fn recipe(recipe: &Recipe) -> Report {
    review_recipe(Path::new("(current draft)"), recipe, "recipe")
}

/// Verify that the recipe can be packed and that its Lua or WASI entry
/// compiles under the built-in validator without executing it.
pub fn check(recipe: &Recipe) -> Result<Vec<String>> {
    let verified = package::check(recipe)?;
    for source in &recipe.sources {
        if matches!(source.target.as_str(), "lua" | "wasi") {
            crate::verify_portable(&source.target, &source.root.join(&source.entry))
                .with_context(|| format!("Check {} entry {}", source.target, source.entry))?;
        }
    }
    Ok(verified)
}

fn review_recipe(path: &Path, recipe: &Recipe, kind: &'static str) -> Report {
    let mut report = Report::new(path, kind);
    let targets: Vec<_> = recipe
        .sources
        .iter()
        .map(|source| source.target.clone())
        .collect();
    match check(recipe) {
        Ok(verified) => {
            report.cover(&verified, true);
            report.finding(
                "info",
                "entries",
                "All declared entry points and platform coverage passed the packaging checks.",
                None,
            );
        }
        Err(error) => {
            report.cover(&targets, false);
            report.finding(
                "error",
                "recipe",
                format!("{error:#}"),
                Some(
                    "Correct the listed folders, filenames or targets, then run Doctor again."
                        .to_owned(),
                ),
            );
        }
    }
    report.readiness(&targets);
    if recipe.update.is_some() {
        report.finding(
            "info",
            "updates",
            "A package with an update source needs a publisher signature.",
            Some("Keep the signing key available for subsequent releases.".to_owned()),
        );
    }
    report
}

/// Inspect a package, JSON recipe, project folder or source file. This function
/// never executes a project, starts a toolchain, installs files or uses the network.
pub fn inspect(path: &Path) -> Result<Report> {
    let path = path
        .canonicalize()
        .with_context(|| format!("Open {}", path.display()))?;
    let metadata = fs::metadata(&path)?;
    if metadata.is_dir() {
        return project::directory(&path);
    }
    ensure!(
        metadata.is_file(),
        "Choose a regular file or project folder"
    );
    if package::is_package(&path) {
        let mut report = Report::new(&path, "package");
        match package::inspect(&path) {
            Ok(info) => {
                report.cover(&info.targets, true);
                if info.format == "exewiz-4" {
                    for row in &mut report.coverage {
                        if row.state == "missing" {
                            row.state = "unsupported";
                        }
                    }
                    report.finding(
                        "info",
                        "platform-specific",
                        format!("Native builds available for {}.", info.targets.join(", ")),
                        None,
                    );
                }
                report.finding(
                    "info",
                    "integrity",
                    format!("Verified {} {} ({}).", info.name, info.version, info.id),
                    None,
                );
                report.finding(
                    "info",
                    "launcher-version",
                    format!("Requires ExeWiz {}+.", info.minimum_launcher()),
                    None,
                );
                if info.signer.is_none() {
                    report.finding(
                        "info",
                        "unsigned",
                        "The package is unsigned.",
                        Some(
                            "Sign release packages to give users a key fingerprint to verify."
                                .to_owned(),
                        ),
                    );
                }
                report.readiness(&info.targets);
            }
            Err(error) => report.finding(
                "error",
                "package",
                format!("{error:#}"),
                Some(
                    "Use a known-good package or rebuild it from the publisher's source files."
                        .to_owned(),
                ),
            ),
        }
        Ok(report)
    } else if extension(&path, "json") && !named(&path, "package.json") {
        load_recipe(&path)
    } else {
        project::file(&path)
    }
}

fn load_recipe(path: &Path) -> Result<Report> {
    let data = bounded_read(path, RECIPE_LIMIT)?;
    match serde_json::from_slice::<Recipe>(&data) {
        Ok(mut recipe) => {
            let parent = path.parent().context("Recipe has no parent directory")?;
            for source in &mut recipe.sources {
                source.root = parent.join(&source.root);
            }
            Ok(review_recipe(path, &recipe, "recipe"))
        }
        Err(error) => {
            let mut report = Report::new(path, "recipe");
            report.finding(
                "error",
                "invalid-recipe",
                format!("Could not read the ExeWiz recipe. {error}"),
                Some(
                    "Use an ExeWiz recipe with id, name, version, mode and sources fields."
                        .to_owned(),
                ),
            );
            Ok(report)
        }
    }
}

fn bounded_read(path: &Path, limit: u64) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?.take(limit + 1).read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() as u64 <= limit,
        "File exceeds the {limit}-byte inspection limit"
    );
    Ok(bytes)
}

fn extension(path: &Path, expected: &str) -> bool {
    path.extension()
        .is_some_and(|ext| ext.eq_ignore_ascii_case(expected))
}

fn named(path: &Path, expected: &str) -> bool {
    path.file_name()
        .is_some_and(|name| name.eq_ignore_ascii_case(expected))
}
