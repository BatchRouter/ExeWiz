//! Terminal publisher. Draft input never grants permission to run a package.
mod form;
#[cfg(test)]
mod tests;
mod view;

use anyhow::{Context, Result, bail, ensure};
use crossterm::event::{self, Event, KeyCode, KeyEvent, KeyEventKind, KeyModifiers};
use exewiz::{
    App, Recipe, doctor, package,
    test_package::{TestReport, test_package},
};
use form::{Edit, Field, Picker, Project, is_json};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::mpsc::{self, Receiver, TryRecvError};
use std::time::Duration;

const START: [(&str, &str); 8] = [
    (
        "Browser game or app",
        "Start with a folder containing a local HTML entry.",
    ),
    (
        "Native application",
        "Set an entry and folder for each of the six desktop targets.",
    ),
    (
        "Open a recipe",
        "Adjust a saved JSON project and build a new release.",
    ),
    (
        "Test a package",
        "Verify a .ewz or .ewiz file and stage each build separately.",
    ),
    (
        "Installed apps",
        "Test or launch a copy in your local library.",
    ),
    (
        "Lua script",
        "Pack a local Lua script using the ExeWiz runtime.",
    ),
    ("WASI program", "Pack a compiled WASI Preview 1 command."),
    (
        "Compatibility doctor",
        "Check a package, recipe, project or source file.",
    ),
];

#[derive(Default, Clone, Copy, PartialEq, Eq, Debug)]
enum Page {
    #[default]
    Home,
    Build,
    Report,
    Doctor,
    Library,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Intent {
    Launch,
    Install,
}

struct Report {
    path: PathBuf,
    test: TestReport,
    compression: Option<String>,
    output: Option<String>,
}

enum Done {
    Checked,
    Tested(Box<Report>),
    Diagnosed(doctor::Report),
    ProgramOutput(String),
    Library(Vec<App>, Vec<String>),
    Message(String),
}

struct Work {
    label: &'static str,
    done: Receiver<Result<Done>>,
    tick: usize,
}

#[derive(Default)]
struct Studio {
    page: Page,
    menu: usize,
    project: Option<Project>,
    editor: Option<Edit>,
    picker: Option<Picker>,
    report: Option<Report>,
    diagnosis: Option<doctor::Report>,
    previous: Page,
    library: Vec<App>,
    selected: usize,
    confirm: Option<Intent>,
    work: Option<Work>,
    error: Option<String>,
    notice: String,
    offset: u16,
    quit: bool,
}

impl Studio {
    fn start(
        &mut self,
        label: &'static str,
        action: impl FnOnce() -> Result<Done> + Send + 'static,
    ) {
        let (send, done) = mpsc::channel();
        self.work = Some(Work {
            label,
            done,
            tick: 0,
        });
        self.notice.clear();
        self.offset = 0;
        std::thread::spawn(move || {
            let _ = send.send(action());
        });
    }

    fn poll(&mut self) -> Result<()> {
        let Some(work) = &mut self.work else {
            return Ok(());
        };
        work.tick = work.tick.wrapping_add(1);
        let done = match work.done.try_recv() {
            Err(TryRecvError::Empty) => return Ok(()),
            Err(TryRecvError::Disconnected) => {
                Err(anyhow::anyhow!("The operation ended unexpectedly."))
            }
            Ok(done) => done,
        };
        self.work = None;
        match done? {
            Done::Checked => {
                if let Some(project) = &mut self.project {
                    project.checked = true;
                }
                self.notice = "Source checks passed. Press B to build and test.".into();
            }
            Done::Tested(report) => {
                if self.page != Page::Report {
                    self.previous = self.page;
                }
                self.report = Some(*report);
                self.page = Page::Report;
            }
            Done::Diagnosed(report) => {
                if self.page != Page::Doctor {
                    self.previous = self.page;
                }
                self.diagnosis = Some(report);
                self.page = Page::Doctor;
            }
            Done::ProgramOutput(output) => {
                if let Some(report) = &mut self.report {
                    report.output = Some(output);
                }
            }
            Done::Library(library, issues) => {
                self.library = library;
                self.selected = 0;
                self.page = Page::Library;
                if !issues.is_empty() {
                    self.error = Some(issues.join("\n"));
                }
            }
            Done::Message(text) => self.notice = text,
        }
        Ok(())
    }

    fn open(&mut self, input: PathBuf) -> Result<()> {
        if input.is_dir() {
            let recipe_path = input.join("recipe.json");
            let portable = [
                ("web", "index.html"),
                ("lua", "main.lua"),
                ("wasi", "main.wasm"),
            ]
            .into_iter()
            .find(|(_, entry)| input.join(entry).is_file());
            if recipe_path.is_file() {
                self.set_project(Project::new(crate::recipe_at(&recipe_path)?)?);
            } else if let Some((target, entry)) = portable {
                self.set_project(Project::portable(input, target, entry)?);
            } else {
                self.set_project(Project::web(input)?);
            }
        } else if package::is_package(&input) {
            self.test(input);
        } else if is_json(&input) {
            self.set_project(Project::new(crate::recipe_at(&input)?)?);
        } else {
            bail!("Expected a portable app folder, JSON recipe or .ewz / .ewiz file.");
        }
        Ok(())
    }

    fn set_project(&mut self, project: Project) {
        self.page = Page::Build;
        self.project = Some(project);
        self.notice.clear();
    }

    fn test(&mut self, path: PathBuf) {
        self.start("Verifying and extracting each target", move || {
            Ok(Done::Tested(Box::new(Report {
                test: test_package(&path)?,
                path,
                compression: None,
                output: None,
            })))
        });
    }

    fn diagnose(&mut self, path: PathBuf) {
        self.start("Checking compatibility", move || {
            Ok(Done::Diagnosed(doctor::inspect(&path)?))
        });
    }

    fn consent(&mut self, intent: Intent) {
        let report = self.report.as_ref().unwrap();
        let path = report.path.clone();
        let digest = report.test.info.digest.clone();
        self.start("Rechecking the selected package", move || {
            let app = exewiz::review(&path)?;
            ensure!(
                app.info.digest == digest,
                "The file changed after testing. Test it again before continuing."
            );
            let text = match intent {
                Intent::Launch => {
                    let output = exewiz::play_tested(&app)?;
                    if app
                        .info
                        .targets
                        .iter()
                        .any(|target| matches!(target.as_str(), "lua" | "wasi"))
                    {
                        return Ok(Done::ProgramOutput(output));
                    }
                    output
                }
                Intent::Install => {
                    ensure!(!app.installed, "This is already the installed copy.");
                    exewiz::install(&app, false)?
                }
            };
            Ok(Done::Message(text))
        });
    }

    fn edit(&mut self, field: Field) {
        let text = match field {
            Field::Folder
            | Field::LuaFolder
            | Field::WasiFolder
            | Field::DoctorPath
            | Field::OpenRecipe
            | Field::OpenPackage => String::new(),
            _ => self.project.as_ref().unwrap().value(field),
        };
        self.editor = Some(Edit::new(field, text));
    }

    fn accept(&mut self) -> Result<()> {
        let edit = self.editor.as_ref().unwrap();
        let mut value = edit.text.trim().to_owned();
        if edit.field.path() {
            if let Some(inner) = value.strip_prefix('"').and_then(|v| v.strip_suffix('"')) {
                value = inner.into();
            }
            ensure!(!value.is_empty(), "Type a path or press Esc to go back.");
        }
        match edit.field {
            Field::Folder => self.set_project(Project::web(value.into())?),
            Field::LuaFolder => {
                self.set_project(Project::portable(value.into(), "lua", "main.lua")?)
            }
            Field::WasiFolder => {
                self.set_project(Project::portable(value.into(), "wasi", "main.wasm")?)
            }
            Field::DoctorPath => self.diagnose(value.into()),
            Field::OpenRecipe => {
                self.set_project(Project::new(crate::recipe_at(Path::new(&value))?)?)
            }
            Field::OpenPackage => {
                ensure!(
                    package::is_package(Path::new(&value)),
                    "Select a .ewz or .ewiz package."
                );
                self.test(value.into());
            }
            Field::Save => {
                self.project.as_ref().unwrap().save(Path::new(&value))?;
                self.notice = format!("Recipe saved to {value}");
            }
            field => {
                self.project.as_mut().unwrap().change(field, value);
                self.notice.clear();
            }
        }
        self.editor = None;
        Ok(())
    }

    fn choose(&mut self, key: KeyCode) -> Result<()> {
        let picker = self.picker.as_mut().unwrap();
        let editor = self.editor.as_mut().unwrap();
        match key {
            KeyCode::Esc => self.picker = None,
            KeyCode::Backspace => {
                if let Some(parent) = picker.dir.parent() {
                    self.picker = Some(Picker::new(editor.field, parent.into())?);
                }
            }
            KeyCode::Enter => {
                let Some(path) = picker.paths.get(picker.index).cloned() else {
                    return Ok(());
                };
                if path.is_dir() && path != picker.dir {
                    self.picker = Some(Picker::new(editor.field, path)?);
                } else {
                    let text = path.to_str().context("Type a UTF-8 path")?.to_owned();
                    *editor = Edit::new(editor.field, text);
                    self.picker = None;
                    self.accept()?;
                }
            }
            _ => navigate(&mut picker.index, picker.paths.len(), key),
        }
        Ok(())
    }

    fn on_build(&mut self, key: KeyCode) -> Result<()> {
        let project = self.project.as_mut().unwrap();
        let fields = project.fields();
        let field = fields[project.selected];
        match key {
            KeyCode::Char('b') | KeyCode::F(5) => {
                let project = project.clone();
                let progress = if project.zipwiz {
                    "Building, trying ZipWiz compression and testing"
                } else {
                    "Building, verifying and testing the package"
                };
                self.start(progress, move || {
                    let path = project.output;
                    let (info, original) = exewiz::build_with_compression(
                        &project.recipe,
                        &path,
                        project.sign,
                        project.zipwiz,
                    )?;
                    let actual = fs::metadata(&path)?.len();
                    let test = test_package(&path)
                        .with_context(|| format!("Built {} but testing failed", path.display()))?;
                    ensure!(
                        test.info.digest == info.digest,
                        "The file changed after packaging."
                    );
                    let compression = project
                        .zipwiz
                        .then(|| exewiz::compression_report(original, actual));
                    Ok(Done::Tested(Box::new(Report {
                        path,
                        test,
                        compression,
                        output: None,
                    })))
                });
            }
            KeyCode::Char('c') => {
                project.checked = false;
                let recipe = project.recipe.clone();
                self.start("Checking source folders and entry points", move || {
                    doctor::check(&recipe)?;
                    Ok(Done::Checked)
                });
            }
            KeyCode::Char('s') => self.edit(Field::Save),
            KeyCode::Char('d') => {
                let recipe = project.recipe.clone();
                self.start("Checking compatibility", move || {
                    Ok(Done::Diagnosed(doctor::recipe(&recipe)))
                });
            }
            KeyCode::Enter | KeyCode::Char(' ') => {
                if matches!(field, Field::Mode | Field::Sign | Field::Compression) {
                    project.change(field, String::new());
                    self.notice.clear();
                } else {
                    self.edit(field);
                }
            }
            KeyCode::Esc => self.home(),
            _ => {
                let before = project.selected;
                navigate(&mut project.selected, fields.len(), key);
                if project.selected != before {
                    self.notice.clear();
                }
            }
        }
        Ok(())
    }

    fn home(&mut self) {
        self.page = Page::Home;
        self.offset = 0;
        self.notice.clear();
    }

    fn key(&mut self, event: KeyEvent) -> Result<()> {
        let key = match event.code {
            KeyCode::Char(c) if self.editor.is_none() => KeyCode::Char(c.to_ascii_lowercase()),
            other => other,
        };
        if key == KeyCode::Char('c') && event.modifiers.contains(KeyModifiers::CONTROL) {
            self.quit = true;
        } else if self.error.is_some() {
            match key {
                KeyCode::Esc | KeyCode::Enter => {
                    self.error = None;
                    self.offset = 0;
                }
                _ => scroll(&mut self.offset, key),
            }
        } else if let Some(intent) = self.confirm {
            match key {
                KeyCode::Char('y' | 'Y') => {
                    self.confirm = None;
                    self.consent(intent);
                }
                KeyCode::Char('n' | 'N') | KeyCode::Esc | KeyCode::Enter => self.confirm = None,
                _ => (),
            }
        } else if self.picker.is_some() {
            self.choose(key)?;
        } else if let Some(edit) = &mut self.editor {
            match key {
                KeyCode::Esc => self.editor = None,
                KeyCode::Enter => self.accept()?,
                KeyCode::F(2) if edit.field.browsable() => {
                    let dir = PathBuf::from(&edit.text);
                    self.picker = Some(Picker::new(
                        edit.field,
                        if dir.is_dir() {
                            dir
                        } else {
                            std::env::current_dir()?
                        },
                    )?);
                }
                _ => edit.key(event),
            }
        } else if key == KeyCode::Char('q') {
            self.quit = true;
        } else {
            match self.page {
                Page::Home => {
                    if let KeyCode::Char(c @ '1'..='8') = key {
                        self.menu = c as usize - '1' as usize;
                    }
                    match key {
                        KeyCode::Enter | KeyCode::Char('1'..='8') => match self.menu {
                            0 => self.edit(Field::Folder),
                            1 => self.set_project(Project::new(crate::starter(true))?),
                            2 => self.edit(Field::OpenRecipe),
                            3 => self.edit(Field::OpenPackage),
                            4 => self.start("Reading your installed apps", || {
                                let (library, issues) = exewiz::library_scan()?;
                                Ok(Done::Library(library, issues))
                            }),
                            5 => self.edit(Field::LuaFolder),
                            6 => self.edit(Field::WasiFolder),
                            _ => self.edit(Field::DoctorPath),
                        },
                        KeyCode::Char('d') if self.project.is_some() => self.page = Page::Build,
                        KeyCode::Esc => self.quit = true,
                        _ => navigate(&mut self.menu, START.len(), key),
                    }
                }
                Page::Build => self.on_build(key)?,
                Page::Library => match key {
                    KeyCode::Esc => self.home(),
                    KeyCode::Enter if !self.library.is_empty() => {
                        self.test(self.library[self.selected].path.clone())
                    }
                    _ => navigate(&mut self.selected, self.library.len(), key),
                },
                Page::Report => match key {
                    KeyCode::Esc => {
                        self.page = self.previous;
                        self.offset = 0;
                        self.notice.clear();
                    }
                    KeyCode::Char('t') => self.test(self.report.as_ref().unwrap().path.clone()),
                    KeyCode::Char('r') => self.confirm = Some(Intent::Launch),
                    KeyCode::Char('i') if self.previous != Page::Library => {
                        self.confirm = Some(Intent::Install)
                    }
                    _ => scroll(&mut self.offset, key),
                },
                Page::Doctor => match key {
                    KeyCode::Esc => {
                        self.page = self.previous;
                        self.offset = 0;
                    }
                    _ => scroll(&mut self.offset, key),
                },
            }
        }
        Ok(())
    }

    fn fail(&mut self, error: anyhow::Error) {
        self.error = Some(format!("{error:#}"));
        self.offset = 0;
    }
}

fn navigate(index: &mut usize, len: usize, code: KeyCode) {
    if len == 0 {
        return;
    }
    *index = match code {
        KeyCode::Up | KeyCode::BackTab | KeyCode::Char('k') => (*index + len - 1) % len,
        KeyCode::Down | KeyCode::Tab | KeyCode::Char('j') => (*index + 1) % len,
        KeyCode::Home => 0,
        KeyCode::End => len - 1,
        KeyCode::PageUp => index.saturating_sub(8),
        KeyCode::PageDown => (*index + 8).min(len - 1),
        _ => *index,
    }
}

fn scroll(offset: &mut u16, code: KeyCode) {
    match code {
        KeyCode::Home => *offset = 0,
        KeyCode::Up | KeyCode::Char('k') => *offset = offset.saturating_sub(1),
        KeyCode::Down | KeyCode::Char('j') => *offset = offset.saturating_add(1),
        KeyCode::PageUp => *offset = offset.saturating_sub(6),
        KeyCode::PageDown => *offset = offset.saturating_add(6),
        _ => (),
    }
}

struct Paste;
impl Drop for Paste {
    fn drop(&mut self) {
        let _ = crossterm::execute!(std::io::stdout(), event::DisableBracketedPaste);
    }
}

pub(super) fn run(input: Option<PathBuf>) -> Result<()> {
    let mut studio = Studio::default();
    if let Some(path) = input
        && let Err(error) = studio.open(path)
    {
        studio.fail(error);
    }
    ratatui::run(|terminal| -> Result<()> {
        crossterm::execute!(std::io::stdout(), event::EnableBracketedPaste)?;
        let _paste = Paste;
        while !studio.quit {
            if let Err(error) = studio.poll() {
                studio.fail(error);
            }
            let frame = terminal.draw(|frame| view::draw(frame, &mut studio))?;
            let too_small = frame.area.width < 52 || frame.area.height < 15;
            if studio.work.is_some() {
                if event::poll(Duration::from_millis(100))? {
                    let _ = event::read()?;
                }
                continue;
            }
            let event = event::read()?;
            if too_small
                && !matches!(&event, Event::Key(key) if key.code == KeyCode::Char('c') && key.modifiers.contains(KeyModifiers::CONTROL))
            {
                continue;
            }
            match event {
                Event::Key(key) if key.kind != KeyEventKind::Release => {
                    if let Err(error) = studio.key(key) {
                        studio.fail(error);
                    }
                }
                Event::Paste(text) if studio.picker.is_none() && studio.error.is_none() => {
                    if let Some(edit) = &mut studio.editor {
                        edit.insert(&text);
                    }
                }
                _ => (),
            }
        }
        Ok(())
    })
}
