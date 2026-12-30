//! The terminal and desktop front ends share all package validation and consent state.
use anyhow::{Context, Result, bail, ensure};
use clap::{CommandFactory, Parser, Subcommand, ValueEnum};
use exewiz::{App, Recipe, Source};
use std::fs;
use std::io::{self, IsTerminal, Write};
use std::path::{Path, PathBuf};
use std::process::ExitCode;

mod builder;
mod creator;
mod dotnet;
use exewiz::lab;
mod tui;

#[derive(Parser)]
#[command(
    version,
    about,
    after_help = "Start a project  ewiz new MyGame --language web\nDiagnose         ewiz doctor MyGame\nBuild & test     ewiz build MyGame -o MyGame.ewz --test\nTerminal         ewiz exec Tool.ewz -- --help\nInteractive      ewiz tui [folder, recipe or package]\nAutomation       ewiz test MyGame.ewz --json\n\n.ewz and .ewiz use the same format."
)]
struct Args {
    #[command(subcommand)]
    command: Option<Operation>,
}

#[derive(Subcommand)]
enum Operation {
    /// Create a small editable project from a starter.
    New {
        project: PathBuf,
        #[arg(short, long, value_enum, default_value_t = creator::Language::Web)]
        language: creator::Language,
    },
    /// Build and run a trusted project locally without creating a distribution.
    Dev {
        #[arg(default_value = ".")]
        project: PathBuf,
    },
    /// Assemble a WebAssembly text file into a checked WASI command.
    Wasm {
        source: PathBuf,
        #[arg(short, long)]
        output: PathBuf,
    },
    /// Build a project you trust or combine six exports into one universal app.
    Build(builder::Build),
    /// Publish one platform from a trusted project for a later universal build.
    Stage(builder::Stage),
    /// Check compatibility without executing project scripts, compilers or apps.
    Doctor {
        #[arg(default_value = ".")]
        project: PathBuf,
        /// Emit machine-readable findings. A failed check exits nonzero.
        #[arg(long)]
        json: bool,
    },
    /// Use the optional ExeWiz SDK in a launched application.
    Sdk(exewiz::sdk::Sdk),
    /// Test SDK samples or build trusted native source packages (experimental).
    Lab(lab::Lab),
    /// Open the interactive builder and tester. Accepts a folder, recipe or package.
    Tui { input: Option<PathBuf> },
    /// Verify and temporarily extract every target without running code.
    Test {
        package: PathBuf,
        /// Emit a JSON report. Any failed check returns a nonzero exit code.
        #[arg(long)]
        json: bool,
    },
    /// Pack a web app or game directory. Only include files you want to share.
    Quick {
        folder: PathBuf,
        #[arg(short, long)]
        output: PathBuf,
        #[arg(long)]
        name: Option<String>,
        #[arg(long)]
        id: Option<String>,
        #[arg(long, default_value = "1.0.0")]
        version: String,
        #[arg(long, default_value = "index.html")]
        entry: String,
        /// Prefer a managed installation, instead of run on open.
        #[arg(long)]
        install: bool,
        /// Stable HTTPS URL or absolute local path to the latest signed package.
        #[arg(long)]
        update: Option<String>,
        #[arg(long)]
        sign: bool,
        /// Try ZipWiz and keep the smaller file. Check the launcher version in the result.
        #[arg(long, value_enum, default_value_t = Compression::Standard)]
        compression: Compression,
        /// Exercise extraction of every target after building.
        #[arg(long)]
        test: bool,
    },
    /// Write a starter recipe without overwriting existing files.
    Init {
        #[arg(default_value = "recipe.json")]
        recipe: PathBuf,
        #[arg(long)]
        native: bool,
    },
    /// Check target coverage and entry points without executing them.
    Check { recipe: PathBuf },
    /// Run dotnet publish on a trusted .csproj and prepare six builds plus a recipe.
    Dotnet(dotnet::Project),
    /// Pack the build folders in a JSON recipe, relative to its location.
    Pack {
        recipe: PathBuf,
        /// Publish only the one to five native targets in this recipe (requires ExeWiz 0.5.0+).
        #[arg(long)]
        platform_specific: bool,
        #[arg(short, long)]
        output: PathBuf,
        /// Sign with the local publisher key. Always enabled for update sources.
        #[arg(long)]
        sign: bool,
        /// Try ZipWiz and keep the smaller file. Check the launcher version in the result.
        #[arg(long, value_enum, default_value_t = Compression::Standard)]
        compression: Compression,
        /// Exercise extraction of every target after building.
        #[arg(long)]
        test: bool,
    },
    /// Verify the entire package and show metadata without launching it.
    Inspect { package: PathBuf },
    /// Verify and run an app. First use requires explicit approval.
    Run {
        package: PathBuf,
        #[arg(long)]
        remember: bool,
        #[arg(long)]
        updates: bool,
        #[arg(long)]
        yes: bool,
    },
    /// Run a native package in this terminal and return its exit status.
    Exec {
        package: PathBuf,
        /// Approve this invocation without reading a prompt from the terminal.
        #[arg(long)]
        yes: bool,
        /// Pass everything after -- to the packaged command as literal arguments.
        #[arg(last = true)]
        args: Vec<std::ffi::OsString>,
    },
    /// Keep a private copy for this account and approve it for direct launch.
    Install {
        package: PathBuf,
        /// Allow signed updates on launch for the installed copy only.
        #[arg(long)]
        updates: bool,
        #[arg(long)]
        yes: bool,
    },
    /// List managed copies and paths.
    List {
        /// Display installed versions without unpacking unchanged packages. Omits permissions.
        #[arg(long)]
        inventory: bool,
    },
    /// Explicitly check and apply a signed update to a file or managed app ID.
    Update { package: PathBuf },
    /// Set automatic signed updates on launch for a file or managed ID.
    Updates { package: PathBuf, choice: Choice },
    /// Revoke automatic launch and update consent. Leaves the package in place.
    Forget { package: PathBuf },
    /// Remove an installed copy by ID. Personal data and source files stay.
    Remove {
        id: String,
        #[arg(long)]
        yes: bool,
    },
}

#[derive(Clone, Copy, ValueEnum)]
enum Compression {
    Standard,
    Zipwiz,
}

#[derive(Clone, Copy, ValueEnum)]
enum Choice {
    On,
    Off,
}

fn recipe_at(path: &Path) -> Result<Recipe> {
    let mut recipe: Recipe = serde_json::from_slice(
        &fs::read(path).with_context(|| format!("Cannot read {}", path.display()))?,
    )
    .with_context(|| format!("Invalid recipe {}", path.display()))?;
    let base = path.parent().unwrap_or_else(|| Path::new("."));
    for entry in &mut recipe.sources {
        entry.root = base.join(&entry.root);
    }
    Ok(recipe)
}

fn package(
    recipe: Recipe,
    output: PathBuf,
    sign: bool,
    test: bool,
    compression: Compression,
    platform_specific: bool,
) -> Result<()> {
    let zipwiz = matches!(compression, Compression::Zipwiz);
    let (info, original) =
        exewiz::build_for_platforms(&recipe, &output, sign, zipwiz, platform_specific)?;
    let actual = fs::metadata(&output)?.len();
    println!(
        "Built {} {} at {} ({actual} bytes)",
        info.name,
        info.version,
        output.display()
    );
    println!(
        "{} · Use ExeWiz {} or later",
        info.format,
        info.minimum_launcher()
    );
    if zipwiz {
        println!("{}", exewiz::compression_report(original, actual));
    }
    println!(
        "Targets: {}\nSHA-256: {}",
        info.targets.join(", "),
        info.digest
    );
    if let Some(key) = info.signer {
        println!("Signing public key: {key}");
    }
    if test {
        let _ = test_file(&output, false)?;
    }
    Ok(())
}

fn test_file(path: &Path, json: bool) -> Result<ExitCode> {
    let result = exewiz::test_package::test_package(path);
    if json {
        let (body, status) = match result {
            Ok(report) => (
                serde_json::json!({"ok": true, "executed": false, "report": report}),
                ExitCode::SUCCESS,
            ),
            Err(error) => (
                serde_json::json!({"ok": false, "executed": false, "error": format!("{error:#}")}),
                ExitCode::FAILURE,
            ),
        };
        println!("{}", serde_json::to_string_pretty(&body)?);
        return Ok(status);
    }
    let report = result?;
    let info = &report.info;
    println!(
        "PASS  {} {}   {}   {}",
        info.name, info.version, info.id, info.mode
    );
    println!("      SHA-256 {}", info.digest);
    println!(
        "      {}",
        if info.signer.is_some() {
            "Signature verified. Confirm the publisher separately."
        } else {
            "Unsigned package"
        }
    );
    for item in report.results {
        println!(
            "PASS  {:<15} {:>5} file(s)  {:>10} bytes   {}",
            item.target, item.files, item.bytes, item.entry
        );
    }
    println!(
        "Verified and extracted every target. No application was run. Test runtime behavior on each intended OS."
    );
    Ok(ExitCode::SUCCESS)
}

fn local_id(name: &str) -> String {
    let slug: String = name
        .chars()
        .filter(char::is_ascii_alphanumeric)
        .map(|c| c.to_ascii_lowercase())
        .take(94)
        .collect();
    format!("local.{}", if slug.is_empty() { "game" } else { &slug })
}

fn starter(native: bool) -> Recipe {
    let inputs = if native {
        vec![
            ("windows-x64", "windows", "MyApp.exe"),
            ("windows-arm64", "windows-arm", "MyApp.exe"),
            ("linux-x64", "linux", "myapp"),
            ("linux-arm64", "linux-arm", "myapp"),
            ("macos-x64", "mac-intel", "MyApp.app"),
            ("macos-arm64", "mac-arm", "MyApp.app"),
        ]
    } else {
        vec![("web", "web", "index.html")]
    };
    Recipe {
        id: "org.example.myapp".into(),
        name: "My App".into(),
        version: "1.0.0".into(),
        mode: "run".into(),
        update: None,
        sources: inputs
            .into_iter()
            .map(|(target, root, entry)| Source {
                target: target.into(),
                root: root.into(),
                entry: entry.into(),
            })
            .collect(),
    }
}

fn by_id(id: &str) -> Result<App> {
    exewiz::library()?
        .into_iter()
        .find(|app| app.info.id == id)
        .with_context(|| format!("No installed app with ID {id}"))
}

fn resolve(input: &Path) -> Result<App> {
    if input.is_file() || input.components().count() != 1 || exewiz::package::is_package(input) {
        exewiz::review(input)
    } else {
        by_id(
            input
                .to_str()
                .context("Expected an app ID or .ewz / .ewiz file")?,
        )
    }
}

fn confirm(app: &App, verb: &str, yes: bool, updates: bool) -> Result<()> {
    println!(
        "{} {} ({})\nFile: \"{}\"",
        app.info.name,
        app.info.version,
        app.info.id,
        exewiz::package::shown_path(&app.path)
    );
    if let Some(target) = app
        .info
        .targets
        .iter()
        .find(|t| matches!(t.as_str(), "lua" | "wasi"))
    {
        println!(
            "Portable {target} program. Output appears in ExeWiz. Only open programs you trust."
        );
    } else if !app.info.targets.iter().any(|t| t == "web") {
        println!("Native software runs with your account's access. ExeWiz is not a sandbox.");
    } else {
        println!("Browser package. The app can use browser features and contact the network.");
    }
    println!(
        "Signing key: {} (identity not verified)",
        app.info.signer.as_deref().unwrap_or("unsigned")
    );
    if updates {
        println!(
            "Updates on launch from {}",
            app.info.update.as_deref().unwrap_or("no source")
        );
    }
    if !yes {
        print!("{verb}? [y/N] ");
        io::stdout().flush()?;
        let mut line = String::new();
        io::stdin().read_line(&mut line)?;
        ensure!(
            matches!(line.trim().to_ascii_lowercase().as_str(), "y" | "yes"),
            "Cancelled"
        );
    }
    Ok(())
}

fn approve_once(question: &str) -> Result<()> {
    ensure!(
        io::stdin().is_terminal(),
        "Review in a terminal or use ewiz exec --yes for a trusted file"
    );
    eprint!("{question} [y/N] ");
    io::stderr().flush()?;
    let mut reply = String::new();
    io::stdin().read_line(&mut reply)?;
    ensure!(
        matches!(reply.trim().to_ascii_lowercase().as_str(), "y" | "yes"),
        "Cancelled"
    );
    Ok(())
}

fn child_exit(status: std::process::ExitStatus) -> Result<ExitCode> {
    #[cfg(unix)]
    {
        use std::os::unix::process::ExitStatusExt;
        if let Some(signal) = status.signal() {
            return Ok(ExitCode::from((128 + signal) as u8));
        }
    }
    std::process::exit(status.code().unwrap_or(1));
}

fn main() -> Result<ExitCode> {
    exewiz::worker_entry();
    let interactive = io::stdin().is_terminal() && io::stdout().is_terminal();
    let mut argv: Vec<_> = std::env::args_os().collect();
    // Bundled copies should print a command the user can actually type.
    if let Some(program) = argv.first_mut() {
        match Path::new(&program).file_name() {
            Some(name) if name.eq_ignore_ascii_case("ewz-cli") => *program = "ewiz".into(),
            Some(name) if name.eq_ignore_ascii_case("ewz-cli.exe") => *program = "ewiz.exe".into(),
            _ => {}
        }
    }
    // The short form accepts only child arguments. A downloaded filename or
    // child option must never provide consent on the user's behalf.
    if argv.get(1).is_some_and(|arg| {
        exewiz::package::is_package(Path::new(arg)) && !arg.as_encoded_bytes().starts_with(b"-")
    }) {
        argv.insert(1, "exec".into());
        if argv.get(3).is_none_or(|arg| arg != "--") {
            argv.insert(3, "--".into());
        }
    }
    let command = match Args::parse_from(argv).command {
        Some(command) => command,
        None if interactive => Operation::Tui { input: None },
        None => {
            Args::command().print_help()?;
            return Ok(ExitCode::SUCCESS);
        }
    };
    match command {
        Operation::New { project, language } => creator::create(&project, language)?,
        Operation::Dev { project } => creator::dev(&project)?,
        Operation::Wasm { source, output } => creator::assemble(&source, &output)?,
        Operation::Build(options) => options.run()?,
        Operation::Stage(options) => options.run()?,
        Operation::Sdk(command) => command.run()?,
        Operation::Lab(lab) => {
            if let Some(status) = lab.run()? {
                return child_exit(status);
            }
        }
        Operation::Doctor { project, json } => {
            let result = exewiz::doctor::inspect(&project);
            if json {
                let data = match &result {
                    Ok(report) => {
                        serde_json::json!({"ok":report.passed(),"executed":false,"report":report})
                    }
                    Err(error) => {
                        serde_json::json!({"ok":false,"executed":false,"error":format!("{error:#}")})
                    }
                };
                println!("{}", serde_json::to_string_pretty(&data)?);
            } else {
                println!(
                    "{}",
                    result
                        .as_ref()
                        .map_err(|error| anyhow::anyhow!("{error:#}"))?
                );
            }
            if !result.is_ok_and(|report| report.passed()) {
                return Ok(ExitCode::FAILURE);
            }
        }
        Operation::Tui { input } => {
            ensure!(
                interactive,
                "The ExeWiz TUI needs an interactive terminal. Use ewiz --help for scriptable commands."
            );
            tui::run(input)?;
        }
        Operation::Test { package, json } => return test_file(&package, json),
        Operation::Quick {
            folder,
            output,
            name,
            id,
            version,
            entry,
            install,
            update,
            sign,
            compression,
            test,
        } => {
            let name = name.unwrap_or_else(|| {
                folder
                    .canonicalize()
                    .unwrap_or_else(|_| folder.clone())
                    .file_name()
                    .unwrap_or_default()
                    .to_string_lossy()
                    .to_string()
            });
            let id = id.unwrap_or_else(|| local_id(&name));
            let mode = if install { "install" } else { "run" }.into();
            let recipe = Recipe {
                id,
                name,
                version,
                mode,
                update,
                sources: vec![Source {
                    target: "web".into(),
                    root: folder,
                    entry,
                }],
            };
            package(recipe, output, sign, test, compression, false)?;
        }
        Operation::Init { recipe, native } => {
            let mut file = fs::File::create_new(&recipe)?;
            file.write_all(&serde_json::to_vec_pretty(&starter(native))?)?;
            println!(
                "Edit the paths in {}, then run ewiz check on that recipe.",
                recipe.display()
            );
        }
        Operation::Dotnet(project) => project.publish()?,
        Operation::Check { recipe } => {
            let checked = exewiz::doctor::check(&recipe_at(&recipe)?)?;
            println!("Passed static packaging checks: {}.", checked.join(", "));
            if let Some(target) = checked
                .iter()
                .find(|target| matches!(target.as_str(), "lua" | "wasi"))
            {
                println!("Portable {target} program for the built-in ExeWiz 0.4+ runtime.");
            } else if checked.iter().any(|target| target == "web") {
                println!("Browser package: Windows, Linux and macOS with a suitable browser.");
            } else {
                println!("Six native builds: Windows, Linux and macOS on x64 and ARM64.");
            }
            println!(
                "Test each OS before distributing. Runtime dependencies, graphics and browser behavior are not tested here."
            );
        }
        Operation::Pack {
            recipe,
            platform_specific,
            output,
            sign,
            compression,
            test,
        } => package(
            recipe_at(&recipe)?,
            output,
            sign,
            test,
            compression,
            platform_specific,
        )?,
        Operation::Inspect { package } => println!(
            "{}",
            serde_json::to_string_pretty(&exewiz::package::inspect(&package)?)?
        ),
        Operation::Exec { package, yes, args } => {
            if let Some(language) = lab::sample_language(&package) {
                if !yes {
                    eprintln!(
                        "ExeWiz SDK ({language}), bundled reference sample. Compiler tools run with your permissions. The .NET SDK may download dependencies."
                    );
                    approve_once("Build and run this sample once?")?;
                }
                println!("{}", lab::terminal_sample(&package, language, &args)?);
                return Ok(ExitCode::SUCCESS);
            }
            let status = if yes && exewiz::package::is_package(&package) {
                exewiz::run_terminal_once(&package, &args)?
            } else {
                let app = resolve(&package)?;
                ensure!(
                    !exewiz::package::is_portable_target(&exewiz::target(&app.info)?),
                    "Use ewiz run for browser, Lua or WASI packages"
                );
                if !app.approved && !yes {
                    eprintln!(
                        "{} {} ({})\nFile: \"{}\"\nSigning key (identity unverified): {}",
                        app.info.name,
                        app.info.version,
                        app.info.id,
                        exewiz::package::shown_path(&app.path),
                        app.info.signer.as_deref().unwrap_or("unsigned")
                    );
                    approve_once("Run native code once with your account's permissions?")?;
                }
                exewiz::run_terminal(&app, &args)?
            };
            return child_exit(status);
        }
        Operation::Run {
            package,
            remember,
            updates,
            yes,
        } => {
            let app = resolve(&package)?;
            if !app.approved || updates && !app.updates {
                confirm(&app, "Run this app", yes, updates || app.updates)?;
            }
            println!(
                "{}",
                exewiz::play(&app, remember || app.approved, updates || app.updates)?
            );
        }
        Operation::Install {
            package,
            updates,
            yes,
        } => {
            let app = exewiz::review(&package)?;
            confirm(
                &app,
                "Install and trust this copy for direct launch",
                yes,
                updates,
            )?;
            println!("{}", exewiz::install(&app, updates)?);
        }
        Operation::List { inventory: true } => {
            println!("{}", serde_json::to_string(&exewiz::inventory()?)?)
        }
        Operation::List { inventory: false } => {
            println!("{}", serde_json::to_string_pretty(&exewiz::library()?)?)
        }
        Operation::Update { package } => println!("{}", exewiz::update(&resolve(&package)?)?),
        Operation::Updates { package, choice } => {
            let app = resolve(&package)?;
            let enabled = matches!(choice, Choice::On);
            exewiz::preferences(&app, app.approved, enabled)?;
            println!(
                "{} updates on launch: {}",
                app.info.name,
                if enabled { "on" } else { "off" }
            );
        }
        Operation::Forget { package } => {
            let app = resolve(&package)?;
            exewiz::preferences(&app, false, false)?;
            println!(
                "Launch and update approval cleared for {}",
                app.path.display()
            );
        }
        Operation::Remove { id, yes } => {
            let app = by_id(&id)?;
            if !app.installed {
                bail!("Only managed copies can be removed");
            }
            confirm(
                &app,
                "Remove this installed copy and menu entry",
                yes,
                false,
            )?;
            println!("{}", exewiz::remove(&app)?);
        }
    }
    Ok(ExitCode::SUCCESS)
}
