use std::path::PathBuf;
use std::sync::mpsc::{self, Receiver, TryRecvError};

use eframe::egui;
use exewiz::doctor;
use exewiz::{App, Recipe};

pub enum Action {
    Library,
    Open(PathBuf, bool),
    Play(App, bool, bool),
    Install(App, bool),
    Remove(App),
    Preferences(App, bool, bool),
    Update(App),
    Check(Recipe),
    Doctor(PathBuf),
    DoctorDraft(Recipe),
    Pack {
        recipe: Recipe,
        path: PathBuf,
        sign: bool,
        zipwiz: bool,
    },
    Register,
    Unregister,
}

pub enum Outcome {
    Library(Vec<App>),
    Opened(App, bool),
    Played(String, Option<App>),
    LibraryChanged(String, Vec<App>),
    ReviewChanged(String, App),
    Checked(Vec<String>),
    Diagnosed(doctor::Report),
    Packed(PathBuf, String),
    Message(String),
}

impl Action {
    const fn label(&self) -> &'static str {
        match self {
            Self::Library => "Reading your library…",
            Self::Open(..) => "Verifying the package…",
            Self::Play(..) => "Opening the app…",
            Self::Install(..) => "Installing for your account…",
            Self::Remove(_) => "Removing the installed copy…",
            Self::Preferences(..) => "Saving preferences…",
            Self::Update(_) => "Checking the update source…",
            Self::Check(_) => "Checking packages and platform coverage…",
            Self::Doctor(_) | Self::DoctorDraft(_) => "Checking release compatibility…",
            Self::Pack { zipwiz: true, .. } => "Building and trying ZipWiz compression…",
            Self::Pack { .. } => "Building the package…",
            Self::Register => "Registering the file type…",
            Self::Unregister => "Removing the file association…",
        }
    }

    fn run(self) -> anyhow::Result<Outcome> {
        Ok(match self {
            Self::Library => {
                let (apps, issues) = exewiz::library_scan()?;
                if issues.is_empty() {
                    Outcome::Library(apps)
                } else {
                    Outcome::LibraryChanged(issues.join(" "), apps)
                }
            }
            Self::Open(path, direct) => Outcome::Opened(exewiz::review(&path)?, direct),
            Self::Play(app, remember, updates) => {
                let message = exewiz::play(&app, remember, updates)?;
                Outcome::Played(message, exewiz::review(&app.path).ok())
            }
            Self::Install(app, updates) => {
                let message = exewiz::install(&app, updates)?;
                Outcome::LibraryChanged(message, exewiz::library()?)
            }
            Self::Remove(app) => {
                let message = exewiz::remove(&app)?;
                Outcome::LibraryChanged(message, exewiz::library()?)
            }
            Self::Preferences(app, remember, updates) => {
                exewiz::preferences(&app, remember, updates)?;
                Outcome::ReviewChanged("Saved preferences.".to_owned(), exewiz::review(&app.path)?)
            }
            Self::Update(app) => {
                let message = exewiz::update(&app)?;
                Outcome::ReviewChanged(message, exewiz::review(&app.path)?)
            }
            Self::Check(recipe) => Outcome::Checked(doctor::check(&recipe)?),
            Self::Doctor(path) => Outcome::Diagnosed(doctor::inspect(&path)?),
            Self::DoctorDraft(recipe) => Outcome::Diagnosed(doctor::recipe(&recipe)),
            Self::Pack {
                recipe,
                path,
                sign,
                zipwiz,
            } => {
                let (info, original) =
                    exewiz::build_with_compression(&recipe, &path, sign, zipwiz)?;
                let actual = std::fs::metadata(&path)?.len();
                let size = if zipwiz {
                    exewiz::compression_report(original, actual)
                } else {
                    format!("{actual} bytes")
                };
                Outcome::Packed(
                    path,
                    format!("{size}\nRequires ExeWiz {}+", info.minimum_launcher()),
                )
            }
            Self::Register => Outcome::Message(exewiz::register_launcher()?),
            Self::Unregister => {
                exewiz::platform::unregister()?;
                Outcome::Message("Removed the ExeWiz file associations.".to_owned())
            }
        })
    }
}

pub struct Job {
    pub label: &'static str,
    done: Receiver<anyhow::Result<Outcome>>,
}

impl Job {
    pub fn start(ctx: egui::Context, action: Action) -> Self {
        let label = action.label();
        let (sender, done) = mpsc::channel();
        std::thread::spawn(move || {
            let result = action.run();
            let _ = sender.send(result);
            ctx.request_repaint();
        });
        Self { label, done }
    }

    pub fn poll(&self) -> Option<anyhow::Result<Outcome>> {
        match self.done.try_recv() {
            Ok(result) => Some(result),
            Err(TryRecvError::Empty) => None,
            Err(TryRecvError::Disconnected) => Some(Err(anyhow::anyhow!(
                "The operation ended before reporting its result."
            ))),
        }
    }
}
