//! What happens when the desktop hands ExeWiz one package: verify it, ask once
//! for code this account has not approved, then run it like any program.
//! The launcher window is never involved.
use crate::{App, manager, package};
use anyhow::Result;
use sha2::{Digest, Sha256};
use std::path::Path;

/// The result of checking a double-clicked package before anything runs.
pub enum Next {
    /// A receipt for this exact path and digest already grants a direct launch.
    Run(App),
    /// First open, or the file changed since it was approved: ask before running.
    Confirm(App, Prompt),
}

/// Text for a small native Yes/No dialog. Plain Yes and No buttons, because
/// custom labels need common controls v6, which ExeWiz.exe does not declare.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Prompt {
    pub title: String,
    pub body: String,
}

/// How a direct run went, split so the caller can stay silent on a plain success.
pub struct Ran {
    pub summary: String,
    /// Update failures, preserved files and portable program output. Empty when
    /// there is nothing the person needs to read.
    pub details: String,
}

/// Verify the archive, its hashes and signature, and that this machine has a
/// build, before deciding whether to ask. A package that cannot run here fails
/// now rather than after the person has agreed to run it.
pub fn prepare(path: &Path) -> Result<Next> {
    let app = manager::review(path)?;
    manager::target(&app.info)?;
    Ok(if app.approved {
        Next::Run(app)
    } else {
        let prompt = prompt(&app);
        Next::Confirm(app, prompt)
    })
}

/// Run a package that is approved or was just confirmed. Confirming records
/// approval for this exact file, so the next double-click opens it directly.
/// Updates stay as they were: off for a first open, since turning them on
/// lets the update source replace the file.
pub fn run(app: &App) -> Result<Ran> {
    let (info, note, output) = manager::launch_parts(app, Some((true, app.updates)))?;
    Ok(Ran {
        summary: format!("Opened {} {}.", info.name, info.version),
        details: format!("{}{output}", note.trim_start()).trim().to_owned(),
    })
}

pub fn prompt(app: &App) -> Prompt {
    let info = &app.info;
    let installer = info.mode == "install";
    let mut body = format!(
        "{} {}\nFile: \"{}\"\n\n",
        info.name,
        info.version,
        package::shown_path(&app.path)
    );
    match info.signer.as_deref() {
        Some(key) => body.push_str(&format!(
            "Signed with key {}. A signature shows the file is intact and from the holder of that key. It does not prove who they are.\n",
            fingerprint(key)
        )),
        None => body.push_str(
            "This package is not signed. Only continue if you trust where it came from.\n",
        ),
    }
    body.push_str(match info.targets.first().map(String::as_str) {
        Some("web") => "It opens in your browser and may use the network.",
        Some("lua" | "wasi") => "It runs in ExeWiz's limited portable runtime.",
        _ if installer => {
            "This is an installer. Its setup runs with your account's permissions and may change your system. ExeWiz does not sandbox it."
        }
        _ => "It runs with your account's permissions. ExeWiz does not sandbox it.",
    });
    body.push_str(
        "\n\nExeWiz remembers a Yes for this exact file and asks again if the file changes.\n\n",
    );
    body.push_str(&if installer {
        format!("Run the {} setup now?", info.name)
    } else {
        format!("Run {} now?", info.name)
    });
    Prompt {
        title: format!(
            "{} {}?",
            if installer { "Install" } else { "Open" },
            info.name
        ),
        body,
    }
}

/// A short fingerprint people can compare with one the publisher lists.
fn fingerprint(key: &str) -> String {
    let digest = hex::decode(key)
        .map(|bytes| hex::encode(Sha256::digest(bytes)))
        .unwrap_or_else(|_| key.to_owned());
    digest
        .as_bytes()
        .chunks(4)
        .take(4)
        .map(|chunk| String::from_utf8_lossy(chunk).into_owned())
        .collect::<Vec<_>>()
        .join(" ")
}
