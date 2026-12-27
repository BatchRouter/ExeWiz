//! Generate trusted starter projects and run one local development build.
use anyhow::{Context, Result, ensure};
use exewiz::{Info, Recipe, Source};
use std::fs;
use std::io::Write;
use std::path::Path;
use std::process::Command;

#[derive(Clone, Copy, clap::ValueEnum)]
pub(super) enum Language {
    Web,
    Lua,
    Wasi,
    #[value(alias = "dotnet")]
    Csharp,
    Rust,
    Go,
    #[value(alias = "c++")]
    Cpp,
    Python,
    Java,
    #[value(alias = "javascript")]
    Node,
}

const WAT: &str = include_str!("../examples/portable/Greeting/main.wat");

pub(super) fn create(project: &Path, language: Language) -> Result<()> {
    let name = project
        .file_name()
        .and_then(|v| v.to_str())
        .context("Choose a new project directory")?;
    exewiz::package::portable_path(name)?;
    let mut slug = super::local_id(name)
        .trim_start_matches("local.")
        .to_owned();
    if slug.as_bytes()[0].is_ascii_digit() {
        slug.insert_str(0, "app");
    }
    let mut files: Vec<(String, Vec<u8>)> = vec![];
    let mut file = |path: &str, body: &str| {
        files.push((path.to_owned(), body.as_bytes().to_vec()));
    };
    match language {
        Language::Web => file("index.html", include_str!("../examples/Orbit/index.html")),
        Language::Lua => file(
            "main.lua",
            include_str!("../examples/portable/Counter/main.lua"),
        ),
        Language::Wasi => {
            file("main.wat", WAT);
            files.push(("main.wasm".into(), wat::parse_str(WAT)?));
        }
        Language::Csharp => {
            file(
                &format!("{slug}.csproj"),
                include_str!("../examples/dotnet/HelloWiz/HelloWiz.csproj"),
            );
            file(
                "Program.cs",
                include_str!("../examples/dotnet/HelloWiz/Program.cs"),
            );
        }
        Language::Rust => {
            file(
                "Cargo.toml",
                &format!(
                    "[package]\nname = \"{slug}\"\nversion = \"1.0.0\"\nedition = \"2024\"\n\n[workspace]\n"
                ),
            );
            file(
                "src/main.rs",
                "fn main() {\n    println!(\"Hello from Rust on {}!\", std::env::consts::OS);\n}\n",
            );
        }
        Language::Go => {
            file("go.mod", &format!("module example.org/{slug}\n\ngo 1.22\n"));
            file(
                "main.go",
                "package main\n\nimport (\n\t\"fmt\"\n\t\"runtime\"\n)\n\nfunc main() {\n\tfmt.Println(\"Hello from Go on\", runtime.GOOS)\n}\n",
            );
        }
        Language::Cpp => {
            file(
                "CMakeLists.txt",
                &format!(
                    "cmake_minimum_required(VERSION 3.20)\nproject({slug} LANGUAGES CXX)\nadd_executable({slug} main.cpp)\ninstall(TARGETS {slug} RUNTIME DESTINATION .)\n"
                ),
            );
            file(
                "main.cpp",
                "#include <iostream>\n\nint main() {\n    std::cout << \"Hello from C++!\\n\";\n}\n",
            );
        }
        Language::Python => file(
            "main.py",
            "import platform\n\nprint('Hello from Python on', platform.system())\n",
        ),
        Language::Java => {
            file(
                "src/main/java/Main.java",
                "public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello from Java!\");\n    }\n}\n",
            );
            file(
                "pom.xml",
                &format!(
                    r#"<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>org.example</groupId><artifactId>{slug}</artifactId><version>1.0.0</version>
  <properties><maven.compiler.release>17</maven.compiler.release></properties>
  <build><plugins>
    <plugin><artifactId>maven-compiler-plugin</artifactId><version>3.13.0</version></plugin>
    <plugin><artifactId>maven-jar-plugin</artifactId><version>3.4.2</version>
      <configuration><archive><manifest><mainClass>Main</mainClass></manifest></archive></configuration>
    </plugin>
  </plugins></build>
</project>
"#
                ),
            );
        }
        Language::Node => {
            file(
                "package.json",
                "{\n  \"private\": true,\n  \"scripts\": { \"build\": \"node build.mjs\" }\n}\n",
            );
            file(
                "build.mjs",
                "import { mkdirSync, copyFileSync } from 'node:fs'\nmkdirSync('dist', { recursive: true })\ncopyFileSync('index.html', 'dist/index.html')\n",
            );
            file("index.html", include_str!("../examples/Orbit/index.html"));
        }
    }
    fs::create_dir(project).with_context(|| {
        format!(
            "Choose a new directory in an existing folder. {} may already exist",
            project.display()
        )
    })?;
    for (relative, bytes) in files {
        let path = project.join(relative);
        fs::create_dir_all(path.parent().unwrap())?;
        fs::File::create_new(path)?.write_all(&bytes)?;
    }
    println!(
        "Created {}. Try ewiz doctor \"{}\" followed by ewiz dev \"{}\".",
        project.display(),
        project.display(),
        project.display()
    );
    Ok(())
}

pub(super) fn assemble(source: &Path, output: &Path) -> Result<()> {
    ensure!(
        source
            .extension()
            .is_some_and(|s| s.eq_ignore_ascii_case("wat"))
            && output
                .extension()
                .is_some_and(|s| s.eq_ignore_ascii_case("wasm")),
        "Use a .wat input and a new .wasm output"
    );
    ensure!(
        source.metadata()?.len() <= 8 * 1024 * 1024,
        "WAT source exceeds 8 MiB"
    );
    let bytes = wat::parse_str(fs::read_to_string(source)?)?;
    let mut file = tempfile::NamedTempFile::new_in(
        output
            .parent()
            .filter(|p| !p.as_os_str().is_empty())
            .unwrap_or(Path::new(".")),
    )?;
    file.write_all(&bytes)?;
    exewiz::verify_portable("wasi", file.path())?;
    wiz_base::save::persist_new(file.into_temp_path(), output)?;
    println!("Assembled {} ({} bytes).", output.display(), bytes.len());
    Ok(())
}

pub(super) fn dev(project: &Path) -> Result<()> {
    let stage = tempfile::Builder::new().prefix("exewiz-dev-").tempdir()?;
    println!("Building and running your trusted local project. No release will be published.");
    let mut entry = super::builder::stage_host(project, stage.path())?;
    let name = project
        .canonicalize()?
        .file_stem()
        .and_then(|s| s.to_str())
        .unwrap_or("Preview")
        .to_string();
    let id = super::local_id(&name);
    let version = "0.0.0-dev".to_string();
    entry.path = entry.path.canonicalize()?;
    if exewiz::package::is_portable_target(&entry.target) {
        let root = stage.path().join(&entry.target).canonicalize()?;
        let relative = entry
            .path
            .strip_prefix(&root)?
            .to_str()
            .context("Entry path is not UTF-8")?
            .replace('\\', "/");
        let recipe = Recipe {
            id,
            name,
            version,
            mode: "run".into(),
            update: None,
            sources: vec![Source {
                target: entry.target,
                root,
                entry: relative,
            }],
        };
        let package = stage.path().join("Preview.ewz");
        exewiz::build(&recipe, &package, false)?;
        println!("{}", exewiz::play_tested(&exewiz::review(&package)?)?);
    } else {
        let info = Info {
            format: "development".into(),
            name,
            id,
            version,
            mode: "run".into(),
            update: None,
            signer: None,
            targets: vec![entry.target.clone()],
            digest: String::new(),
        };
        let env = exewiz::sdk::environment(&info, &entry)?;
        #[cfg(not(target_os = "macos"))]
        let status = Command::new(&entry.path)
            .current_dir(entry.path.parent().unwrap())
            .envs(env)
            .status()?;
        #[cfg(target_os = "macos")]
        let status = {
            let mut command = Command::new("/usr/bin/open");
            command.args(["-n", "-W"]);
            if let Some(home) = std::env::var_os("EXEWIZ_HOME") {
                let mut pair = std::ffi::OsString::from("EXEWIZ_HOME=");
                pair.push(home);
                command.arg("--env").arg(pair);
            }
            for (key, value) in env {
                let mut pair = std::ffi::OsString::from(format!("{key}="));
                pair.push(value);
                command.arg("--env").arg(pair);
            }
            command.arg(&entry.path).status()?
        };
        ensure!(status.success(), "Development app returned {status}");
    }
    Ok(())
}
