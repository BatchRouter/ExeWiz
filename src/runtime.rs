//! Execute portable commands in a short-lived child. Windows uses a fresh
//! process for the native SDK environment so ShellExecute retains its policy checks.
mod lua;
mod wasi;
use crate::{Entry, Info, platform, sdk};
use anyhow::{Context, Result, bail, ensure};
use std::io::{Read, Seek, Write};
use std::path::Path;
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

const WORKER: &str = "--exewiz-runtime-v1";
const OUTPUT_LIMIT: usize = 64 * 1024;

fn source(target: &str, path: &Path) -> Result<Vec<u8>> {
    let limit = match target {
        "lua" => 8 * 1024 * 1024,
        "wasi" => 32 * 1024 * 1024,
        _ => bail!("Unknown portable runtime"),
    };
    ensure!(
        path.symlink_metadata()?.is_file(),
        "Expected an ordinary program file"
    );
    let mut bytes = vec![];
    std::fs::File::open(path)?
        .take(limit + 1)
        .read_to_end(&mut bytes)?;
    ensure!(
        !bytes.is_empty() && bytes.len() as u64 <= limit,
        "Invalid {target} program length"
    );
    Ok(bytes)
}

/// Compile a portable entry for validation. Never instantiate or execute its code.
pub fn verify_portable(target: &str, path: &Path) -> Result<()> {
    match target {
        "lua" => {
            lua::check(&source(target, path)?)?;
        }
        "wasi" => {
            wasi::check(&source(target, path)?)?;
        }
        _ => {}
    }
    Ok(())
}

pub(super) fn launch(info: &Info, entry: &Entry) -> Result<String> {
    if entry.target == "web" {
        platform::launch(entry)?;
        return Ok(String::new());
    }
    let portable = matches!(entry.target.as_str(), "lua" | "wasi");
    let mut cmd = Command::new(std::env::current_exe()?);
    cmd.arg(WORKER).arg(&entry.target).arg(&entry.path);
    if !portable {
        let env = sdk::environment(info, entry)?;
        if !cfg!(windows) {
            platform::launch_with_env(entry, &env)?;
            return Ok(String::new());
        }
        cmd.envs(&env);
    }
    // A file avoids deadlocking on full stdout buffers or inherited pipe handles.
    let mut log = tempfile::tempfile()?;
    let mut child = cmd
        .stdin(Stdio::piped())
        .stdout(Stdio::from(log.try_clone()?))
        .stderr(Stdio::null())
        .spawn()
        .context("Start ExeWiz runtime")?;
    let result = (|| -> Result<_> {
        let mut input = child.stdin.take().context("Runtime input is unavailable")?;
        serde_json::to_writer(&mut input, info)?;
        drop(input);
        let deadline = Instant::now() + Duration::from_secs(if portable { 15 } else { 120 });
        loop {
            if let Some(status) = child.try_wait()? {
                break Ok(status);
            }
            ensure!(
                Instant::now() < deadline,
                "ExeWiz runtime time limit exceeded"
            );
            std::thread::sleep(Duration::from_millis(15));
        }
    })();
    let status = result.inspect_err(|_| {
        let _ = child.kill();
        let _ = child.wait();
    })?;
    log.rewind()?;
    let mut bytes = vec![];
    log.take(OUTPUT_LIMIT as u64 + 1).read_to_end(&mut bytes)?;
    ensure!(
        bytes.len() <= OUTPUT_LIMIT,
        "Program exceeded the output limit"
    );
    let text: String = String::from_utf8_lossy(&bytes)
        .chars()
        .filter(|c| !c.is_control() || matches!(c, '\n' | '\t'))
        .collect();
    if !status.success() {
        bail!("ExeWiz runtime failed ({status}). {}", text.trim());
    }
    Ok(if text.is_empty() {
        text
    } else {
        format!("\n{}", text.trim_end())
    })
}

fn execute() -> Result<Vec<u8>> {
    let mut args = std::env::args_os().skip(2);
    let target = args
        .next()
        .and_then(|v| v.into_string().ok())
        .context("Missing target")?;
    let path = args.next().context("Missing staged entry")?.into();
    ensure!(args.next().is_none(), "Unexpected runtime arguments");
    let info: Info = serde_json::from_reader(std::io::stdin().lock().take(16384))?;
    let entry = Entry { target, path };
    ensure!(
        crate::target(&info)? == entry.target && entry.path.is_absolute(),
        "Wrong runtime target"
    );
    match entry.target.as_str() {
        "lua" => lua::run(&source("lua", &entry.path)?, &info, &entry),
        "wasi" => wasi::run(&source("wasi", &entry.path)?, &info),
        #[cfg(windows)]
        "windows-x64" | "windows-arm64" => {
            ensure!(
                std::env::var("EXEWIZ_APP_ID").ok().as_ref() == Some(&info.id),
                "Missing SDK context"
            );
            platform::launch(&entry)?;
            Ok(vec![])
        }
        _ => bail!("Unsupported runtime target"),
    }
}

/// Called before normal argument parsing by both launchers.
pub fn worker_entry() {
    if std::env::args_os().nth(1).is_some_and(|s| s == WORKER) {
        let (bytes, code) = match execute() {
            Ok(bytes) => (bytes, 0),
            Err(error) => (format!("{error:#}").into_bytes(), 1),
        };
        let _ = std::io::stdout()
            .lock()
            .write_all(&bytes[..bytes.len().min(OUTPUT_LIMIT)]);
        std::process::exit(code);
    }
}
