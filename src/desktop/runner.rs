//! Double-click path: no launcher window. Native dialogs appear only to ask
//! before a first run, to show what went wrong, or to show text a portable
//! program printed.
use std::path::Path;

use exewiz::direct::{self, Next, Prompt};
#[cfg(not(windows))]
use rfd::MessageDialogResult;
use rfd::{MessageButtons, MessageDialog, MessageLevel};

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
#[cfg(not(windows))]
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

/// The dialog of rfd always starts on Yes, so Enter would run unknown code.
#[cfg(windows)]
fn confirm(prompt: &Prompt) -> bool {
    use windows_sys::Win32::UI::WindowsAndMessaging::{
        IDYES, MB_DEFBUTTON2, MB_ICONWARNING, MB_SETFOREGROUND, MB_YESNO, MessageBoxW,
    };
    let wide = |text: &str| text.encode_utf16().chain([0]).collect::<Vec<_>>();
    let (body, title) = (wide(&prompt.body), wide(&prompt.title));
    let answer = unsafe {
        MessageBoxW(
            std::ptr::null_mut(),
            body.as_ptr(),
            title.as_ptr(),
            MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2 | MB_SETFOREGROUND,
        )
    };
    answer == IDYES
}

/// rfd hands Linux dialogs to zenity as plain text, in which zenity still reads
/// backslash escapes. A package name with `\n` in it could otherwise add lines
/// of its own to the question.
fn dialog_text(text: &str) -> String {
    if cfg!(target_os = "linux") {
        text.replace('\\', "\\\\")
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

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;

    #[test]
    fn a_name_cannot_add_lines_to_a_question() {
        assert_eq!(
            dialog_text(r"Tom\n\nVerified & <b>"),
            r"Tom\\n\\nVerified & <b>"
        );
    }
}
