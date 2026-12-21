//! Double-click path: no launcher window. Native dialogs appear only to ask
//! before a first run, to show what went wrong, or to show text a portable
//! program printed.
use std::path::Path;

use exewiz::direct::{self, Next, Prompt};
use rfd::{MessageButtons, MessageDialog, MessageDialogResult, MessageLevel};

pub fn open(path: &Path) -> i32 {
    let result = (|| -> anyhow::Result<Option<direct::Ran>> {
        if let Some(language) = exewiz::lab::sample_language(path) {
            let network = if language == "csharp" {
                " This build may download .NET dependencies."
            } else {
                ""
            };
            let prompt = Prompt {
                title: "Open the ExeWiz SDK sample?".to_owned(),
                body: format!(
                    "This file matches the built-in {language} example. Build and run it using your local developer tools?{network} The program runs with your account's permissions."
                ),
            };
            if confirm(&prompt) {
                exewiz::lab::open_sample(path, language)?;
            }
            return Ok(None);
        }
        let app = match direct::prepare(path)? {
            Next::Run(app) => app,
            Next::Confirm(app, prompt) if confirm(&prompt) => app,
            Next::Confirm(..) => return Ok(None),
        };
        direct::run(&app).map(Some)
    })();
    match result {
        Ok(Some(ran)) => {
            if !ran.details.is_empty() {
                show(MessageLevel::Info, &ran.summary, &ran.details);
            }
            0
        }
        Ok(None) => 0,
        Err(error) => {
            let name = path.file_name().map_or_else(
                || path.display().to_string(),
                |name| name.to_string_lossy().into_owned(),
            );
            show(
                MessageLevel::Error,
                &format!("Could not open {name}"),
                &format!("{error:#}"),
            );
            1
        }
    }
}

/// Anything but an explicit Yes, including a dialog that could not be shown
/// (Linux without zenity), leaves the package unapproved and not run.
fn confirm(prompt: &Prompt) -> bool {
    matches!(
        MessageDialog::new()
            .set_level(MessageLevel::Warning)
            .set_title(&prompt.title)
            .set_description(dialog_text(&prompt.body))
            .set_buttons(MessageButtons::YesNo)
            .show(),
        MessageDialogResult::Yes | MessageDialogResult::Ok
    )
}

/// rfd hands Linux dialogs to zenity, which parses the text as Pango markup.
/// A package name or program output with `&` or `<` would otherwise blank the
/// label, hiding the warnings the question depends on, or restyle it.
fn dialog_text(text: &str) -> String {
    if cfg!(target_os = "linux") {
        text.replace('&', "&amp;")
            .replace('<', "&lt;")
            .replace('>', "&gt;")
    } else {
        text.to_owned()
    }
}

fn show(level: MessageLevel, title: &str, text: &str) {
    let _ = MessageDialog::new()
        .set_level(level)
        .set_title(title)
        .set_description(dialog_text(text))
        .set_buttons(MessageButtons::Ok)
        .show();
}
