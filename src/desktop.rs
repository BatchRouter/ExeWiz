#![cfg_attr(target_os = "windows", windows_subsystem = "windows")]
#![allow(non_snake_case)]

#[path = "desktop/job.rs"]
mod job;
#[path = "desktop/packager.rs"]
mod packager;
#[path = "desktop/runner.rs"]
mod runner;

use std::path::PathBuf;

use eframe::egui::{self, Frame, Key, Layout, Margin, Modifiers, RichText, Ui, vec2};
use exewiz::App;
use exewiz::doctor;
use exewiz::package::{PACKAGE_EXTENSIONS, is_package};
use job::{Action, Job, Outcome};
use packager::Packager;
use sha2::{Digest, Sha256};
use wiz_ui::settings::{SettingsPage, SettingsState, settings_card, settings_view};
use wiz_ui::{Button, Icon, Product};

const PRODUCT: Product = Product::ExeWiz;
const ICON_SIZE: usize = 64;
const ICON_PIXELS: &[u8; ICON_SIZE * ICON_SIZE * 4] = include_bytes!("../assets/exewiz.rgba");
const SETTINGS_PAGES: &[SettingsPage<'_>] = &[SettingsPage {
    id: "opening",
    title: "Opening packages",
    keywords: &[
        "file type",
        "handler",
        "double-click",
        "association",
        "register",
    ],
}];

/// Starter commands shown on the Make page, in the order an author runs them.
const STARTER_COMMANDS: &str = "ewiz new MyApp --language web
ewiz doctor MyApp
ewiz build MyApp --universal -o MyApp.ewz --test
ewiz quick ./my-web-game --name \"My Game\" -o MyGame.ewz --test";

const DOCS: &[(&str, &str)] = &[
    (
        "Packaging guide",
        "https://github.com/BatchRouter/ExeWiz/blob/main/docs/packaging.md",
    ),
    (
        "Build adapters",
        "https://github.com/BatchRouter/ExeWiz/blob/main/docs/build.md",
    ),
    (
        "Terminal reference",
        "https://github.com/BatchRouter/ExeWiz/blob/main/TERMINAL.md",
    ),
    (
        "Lua and WebAssembly",
        "https://github.com/BatchRouter/ExeWiz/blob/main/docs/portable.md",
    ),
    (
        "Optional SDK",
        "https://github.com/BatchRouter/ExeWiz/blob/main/docs/sdk.md",
    ),
];

fn main() -> eframe::Result {
    exewiz::worker_entry();
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    // `--manage` keeps the review window for authors and for changing a
    // package's preferences. Everything else that names a package runs it.
    let manage = args.first().is_some_and(|arg| arg == "--manage");
    let startup = args.iter().map(PathBuf::from).find(|path| is_package(path));
    if let Some(path) = startup.as_deref()
        && !manage
    {
        std::process::exit(runner::open(path));
    }
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([740.0, 730.0])
            .with_min_inner_size([490.0, 420.0])
            .with_drag_and_drop(true)
            .with_icon(egui::IconData {
                rgba: ICON_PIXELS.to_vec(),
                width: ICON_SIZE as u32,
                height: ICON_SIZE as u32,
            }),
        ..Default::default()
    };
    eframe::run_native(
        "ExeWiz",
        options,
        Box::new(move |cc| {
            wiz_ui::configure_product(&cc.egui_ctx, PRODUCT);
            let mut desktop = Desktop::default();
            if let Some(path) = startup {
                // Review only: an approved package must not start and close the window.
                desktop.open(cc.egui_ctx.clone(), path, false);
            } else if std::env::args_os()
                .nth(1)
                .is_some_and(|arg| arg == "--pack")
            {
                desktop.page = Page::Pack;
            }
            Ok(Box::new(desktop))
        }),
    )
}

#[derive(Clone, Copy, PartialEq, Eq, Default)]
enum Page {
    #[default]
    Make,
    Library,
    Review,
    Pack,
    Doctor,
    Settings,
}

struct Review {
    app: App,
    remember: bool,
    updates: bool,
    removing: bool,
}

impl From<App> for Review {
    fn from(app: App) -> Self {
        Self {
            remember: app.approved,
            updates: app.updates,
            app,
            removing: false,
        }
    }
}

#[derive(Default)]
struct Desktop {
    page: Page,
    apps: Vec<App>,
    review: Option<Review>,
    packager: Packager,
    diagnosis: Option<doctor::Report>,
    settings: SettingsState,
    job: Option<Job>,
    notice: Option<(bool, String)>,
    may_close_after_play: bool,
}

impl Desktop {
    fn begin(&mut self, ctx: egui::Context, action: Action) {
        self.notice = None;
        if matches!(action, Action::Doctor(_) | Action::DoctorDraft(_)) {
            self.page = Page::Doctor;
            self.diagnosis = None;
        }
        self.job = Some(Job::start(ctx, action));
    }

    fn load_library(&mut self, ctx: egui::Context) {
        self.begin(ctx, Action::Library);
    }

    fn open(&mut self, ctx: egui::Context, path: PathBuf, startup: bool) {
        self.may_close_after_play = startup;
        self.page = Page::Review;
        self.review = None;
        self.begin(ctx, Action::Open(path, startup));
    }

    fn open_picker(&mut self, ctx: egui::Context, window: &eframe::Frame) {
        if let Some(path) = rfd::FileDialog::new()
            .set_parent(window)
            .add_filter("ExeWiz packages", &PACKAGE_EXTENSIONS)
            .pick_file()
        {
            self.open(ctx, path, false);
        }
    }

    fn finish_job(&mut self, ctx: &egui::Context, result: anyhow::Result<Outcome>) {
        match result {
            Err(error) => {
                self.notice = Some((true, format!("{error:#}")));
                self.may_close_after_play = false;
            }
            Ok(Outcome::Library(apps)) => self.apps = apps,
            Ok(Outcome::Opened(app, direct)) => {
                self.review = Some(app.clone().into());
                if direct && app.approved {
                    if app
                        .info
                        .targets
                        .iter()
                        .any(|target| matches!(target.as_str(), "lua" | "wasi"))
                    {
                        self.may_close_after_play = false;
                    }
                    let updates = app.updates;
                    self.begin(ctx.clone(), Action::Play(app, true, updates));
                } else {
                    self.may_close_after_play = false;
                }
            }
            Ok(Outcome::Played(text, updated_review)) => {
                if self.may_close_after_play && !text.contains("Update unavailable.") {
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                }
                self.may_close_after_play = false;
                if let Some(app) = updated_review {
                    self.review = Some(app.into());
                }
                self.notice = Some((false, text));
            }
            Ok(Outcome::LibraryChanged(text, apps)) => {
                self.apps = apps;
                self.review = None;
                self.page = Page::Library;
                self.may_close_after_play = false;
                self.notice = Some((false, text));
            }
            Ok(Outcome::ReviewChanged(text, app)) => {
                self.review = Some(app.into());
                self.notice = Some((false, text));
            }
            Ok(Outcome::Checked(targets)) => self.packager.checked = Some(targets),
            Ok(Outcome::Diagnosed(report)) => self.diagnosis = Some(report),
            Ok(Outcome::Packed(path, size)) => {
                self.packager.output = Some(path.clone());
                self.notice = Some((false, format!("Created {}\n{size}", path.display())));
            }
            Ok(Outcome::Message(text)) => self.notice = Some((false, text)),
        }
    }

    fn header(&mut self, root: &mut Ui, window: &eframe::Frame) {
        let palette = wiz_ui::palette(root.ctx());
        egui::Panel::top("exewiz-header")
            .exact_size(54.0)
            .show_separator_line(false)
            .frame(
                Frame::new()
                    .fill(palette.panel)
                    .inner_margin(Margin::symmetric(16, 0)),
            )
            .show_inside(root, |ui| {
                ui.horizontal_centered(|ui| {
                    // Leave room for both actions even when the brand or tab labels are hidden.
                    let width = ui.available_width();
                    let compact_tabs = width < 540.0;
                    wiz_ui::mark::show(ui, PRODUCT, 24.0).on_hover_text(PRODUCT.name());
                    if width >= 610.0 {
                        ui.label(
                            wiz_ui::fonts::weight(ui.ctx(), "ExeWiz", wiz_ui::fonts::BRAND)
                                .size(18.0),
                        );
                        ui.add_space(5.0);
                    }
                    wiz_ui::header::divider(ui);
                    ui.add_space(5.0);
                    ui.add_enabled_ui(self.job.is_none(), |ui| {
                        if ui
                            .add(Button::tab(self.page == Page::Make, Icon::Create, "Make"))
                            .clicked()
                        {
                            self.page = Page::Make;
                            self.notice = None;
                        }
                        if ui
                            .add(Button::tab(self.page == Page::Pack, Icon::Archive, "Pack"))
                            .clicked()
                        {
                            self.page = Page::Pack;
                            self.notice = None;
                        }
                        let doctor = Button::tab(self.page == Page::Doctor, Icon::Test, "Doctor");
                        if ui
                            .add(if compact_tabs {
                                doctor.icon_only()
                            } else {
                                doctor
                            })
                            .clicked()
                        {
                            self.page = Page::Doctor;
                            self.notice = None;
                        }
                        let library =
                            Button::tab(self.page == Page::Library, Icon::Application, "Library");
                        if ui
                            .add(if compact_tabs {
                                library.icon_only()
                            } else {
                                library
                            })
                            .clicked()
                        {
                            self.page = Page::Library;
                            self.load_library(ui.ctx().clone());
                        }
                        ui.with_layout(Layout::right_to_left(egui::Align::Center), |ui| {
                            let mut settings = Button::quiet(Icon::Settings, "Settings");
                            if ui.available_width() < 270.0 {
                                settings = settings.icon_only();
                            }
                            if ui.add(settings).clicked() {
                                self.page = Page::Settings;
                                self.notice = None;
                            }
                            let open = Button::secondary(Icon::Open, "Open package");
                            let icon_only = width < 610.0 || ui.available_width() < 150.0;
                            if ui
                                .add(if icon_only { open.icon_only() } else { open })
                                .on_hover_text("Review, test or install a package")
                                .clicked()
                            {
                                self.open_picker(ui.ctx().clone(), window);
                            }
                        });
                    });
                });
            });
    }

    /// The no-file start page. Running packages needs no window, so this page
    /// is for people making them.
    fn make(&mut self, ui: &mut Ui) {
        heading(
            ui,
            "Make an .ewz package",
            "Double-clicking an .ewz file runs it. This window is for building, checking and testing packages.",
        );
        settings_card(
            ui,
            "Pack existing builds",
            Some(
                "Turn a web game, or your Windows, Linux and Mac builds, into one file. Sign it and try ZipWiz compression.",
            ),
            |ui| {
                if ui
                    .add(Button::primary(Icon::Archive, "Start packing"))
                    .clicked()
                {
                    self.page = Page::Pack;
                    self.notice = None;
                }
            },
        );
        ui.add_space(12.0);
        settings_card(
            ui,
            "Check a project first",
            Some("The doctor reads a folder, recipe or package without running anything."),
            |ui| {
                if ui
                    .add(Button::secondary(Icon::Test, "Open the doctor"))
                    .clicked()
                {
                    self.page = Page::Doctor;
                    self.notice = None;
                }
            },
        );
        ui.add_space(12.0);
        settings_card(
            ui,
            "Build from the terminal",
            Some(
                "Create a starter project, check it, then build and test a package. `ewiz tui` opens the keyboard builder.",
            ),
            |ui| {
                code_value(ui, STARTER_COMMANDS);
                if ui.add(Button::quiet(Icon::Copy, "Copy commands")).clicked() {
                    ui.ctx().copy_text(STARTER_COMMANDS.to_owned());
                }
            },
        );
        ui.add_space(12.0);
        settings_card(ui, "Documentation", None, |ui| {
            ui.horizontal_wrapped(|ui| {
                for (label, url) in DOCS {
                    ui.hyperlink_to(*label, *url);
                }
            });
        });
        ui.add_space(12.0);
        settings_card(
            ui,
            "Run packages with a double-click",
            Some(
                "The installer sets this up. If you use the ZIP or tarball kit, register this copy of ExeWiz for your account.",
            ),
            |ui| {
                if ui
                    .add(Button::secondary(Icon::Link, "Enable double-click"))
                    .clicked()
                {
                    self.begin(ui.ctx().clone(), Action::Register);
                }
            },
        );
    }

    fn library(&mut self, ui: &mut Ui, window: &eframe::Frame) {
        heading(
            ui,
            "Your library",
            "Installed copies. Each one also has a menu shortcut that runs it directly.",
        );
        if self.apps.is_empty() {
            settings_card(
                ui,
                "Nothing installed",
                Some(
                    "Open a package and choose Install to keep a copy here. Most packages need no install: double-click them to run.",
                ),
                |ui| {
                    if ui
                        .add(Button::secondary(Icon::Open, "Open package"))
                        .clicked()
                    {
                        self.open_picker(ui.ctx().clone(), window);
                    }
                },
            );
            return;
        }

        let mut selected = None;
        for app in &self.apps {
            ui.push_id(&app.info.id, |ui| {
                let description = format!(
                    "Version {} · {}",
                    app.info.version,
                    if app.updates {
                        "Updates on"
                    } else {
                        "Updates off"
                    },
                );
                settings_card(ui, &app.info.name, Some(&description), |ui| {
                    ui.horizontal_wrapped(|ui| {
                        if ui.add(Button::primary(Icon::Play, "Run")).clicked() {
                            selected = Some(Action::Open(app.path.clone(), app.approved));
                        }
                        if ui
                            .add(Button::secondary(Icon::Settings, "Manage"))
                            .clicked()
                        {
                            selected = Some(Action::Open(app.path.clone(), false));
                        }
                    });
                });
            });
        }
        if let Some(action) = selected {
            self.review = None;
            self.page = Page::Review;
            self.may_close_after_play = false;
            self.begin(ui.ctx().clone(), action);
        }
    }

    fn doctor(&mut self, ui: &mut Ui, window: &eframe::Frame) {
        heading(
            ui,
            "Compatibility doctor",
            "Check a package, recipe or project folder without running it.",
        );
        let mut selected = None;
        ui.horizontal_wrapped(|ui| {
            if ui
                .add(Button::secondary(Icon::Folder, "Choose folder…"))
                .clicked()
            {
                selected = rfd::FileDialog::new().set_parent(window).pick_folder();
            }
            if ui
                .add(Button::secondary(Icon::Open, "Choose file…"))
                .clicked()
            {
                selected = rfd::FileDialog::new().set_parent(window).pick_file();
            }
        });
        if let Some(path) = selected {
            self.begin(ui.ctx().clone(), Action::Doctor(path));
        }
        let Some(report) = &self.diagnosis else {
            return;
        };
        ui.add_space(12.0);
        let title = if report.passed() {
            "Static checks passed"
        } else {
            "Action needed"
        };
        let source = format!("{} · {}", report.kind, report.input.display());
        settings_card(ui, title, Some(&source), |ui| {
            if let Some(project) = report.project {
                ui.label(project);
            }
            for row in &report.coverage {
                ui.label(format!(
                    "{} · {}",
                    packager::target_label(row.target),
                    row.state
                ));
            }
        });
        for finding in &report.findings {
            let color = match finding.level {
                "error" => ui.visuals().error_fg_color,
                "warning" => ui.visuals().warn_fg_color,
                _ => wiz_ui::palette(ui.ctx()).text,
            };
            ui.label(RichText::new(&finding.message).color(color));
            if let Some(suggestion) = &finding.suggestion {
                ui.label(suggestion);
            }
        }
        ui.label("Test the release on each intended OS before sharing.");
    }

    fn review(&mut self, ui: &mut Ui) {
        let Some(review) = self.review.as_mut() else {
            heading(
                ui,
                "Open a package",
                "Choose an .ewz or .ewiz file from your computer.",
            );
            return;
        };

        let info = &review.app.info;
        let mode = if info.mode == "install" {
            "Installer"
        } else {
            "Run directly"
        };
        heading(
            ui,
            &info.name,
            &format!("Version {} · {}", info.version, mode),
        );

        let target = exewiz::target(info);
        let can_use = target.is_ok();
        let about = match target {
            Ok(platform) if platform == "web" => "Opens in your default browser".to_owned(),
            Ok(platform) if platform == "lua" => "Runs using ExeWiz's Lua runtime".to_owned(),
            Ok(platform) if platform == "wasi" => "Runs using ExeWiz's WASI runtime".to_owned(),
            Ok(platform) => format!("Build selected for {}", packager::target_label(&platform)),
            Err(error) => format!("{error:#}"),
        };
        settings_card(ui, "Package", Some(&about), |ui| {
            let trust = match info.signer {
                Some(_) => "Signature verified. Match the signing key with the publisher.",
                None => "Unsigned package. Make sure you trust its source.",
            };
            ui.label(trust);
            ui.label(match info.targets.first().map(String::as_str) {
                Some("web") => "The page may access the network using your browser.",
                Some("lua" | "wasi") => "Program output appears here after the run ends.",
                _ => "Run opens the app with your account's permissions.",
            });
            if can_use && info.format == "exewiz-4" {
                ui.label(format!(
                    "Available for {}",
                    packager::target_list(&info.targets)
                ));
            }
            egui::CollapsingHeader::new("Details").show(ui, |ui| {
                ui.label(format!("ID · {}", info.id));
                ui.label(format!("Builds · {}", packager::target_list(&info.targets)));
                ui.label(format!("Requires ExeWiz {}+", info.minimum_launcher()));
                ui.label(format!(
                    "Source · {}",
                    exewiz::package::shown_path(&review.app.path)
                ));
                if let Some(key) = &info.signer {
                    if let Ok(bytes) = hex::decode(key) {
                        ui.label("Signing key fingerprint · SHA-256");
                        code_value(ui, &hex::encode(Sha256::digest(bytes)));
                    }
                    ui.label("Signing key");
                    code_value(ui, key);
                }
                ui.label("SHA-256");
                code_value(ui, &info.digest);
            });
        });

        let can_update = info.signer.is_some() && info.update.is_some();
        let mut action = None;
        let mut back = false;
        ui.add_space(10.0);
        ui.add_enabled_ui(can_use, |ui| {
            wiz_ui::checkbox(
                ui,
                &mut review.remember,
                if review.app.installed {
                    "Run directly from my library and shortcut"
                } else {
                    "Remember permission for this package"
                },
            );
            if !review.app.installed {
                ui.label("Install keeps a separate copy and approves it for direct launch.");
            }
            if can_update {
                wiz_ui::checkbox(ui, &mut review.updates, "Update automatically when opening");
                if let Some(source) = &info.update {
                    let palette = wiz_ui::palette(ui.ctx());
                    ui.label(
                        RichText::new(format!("Update source · {source}"))
                            .size(12.0)
                            .color(palette.muted),
                    );
                }
            }
            ui.add_space(8.0);
            let run = if info.targets.iter().any(|target| target == "web") {
                "Play"
            } else {
                "Run"
            };
            ui.horizontal_wrapped(|ui| {
                let play = Action::Play(review.app.clone(), review.remember, review.updates);
                let install = Action::Install(review.app.clone(), review.updates);
                if info.mode == "install" && !review.app.installed {
                    if ui.add(Button::primary(Icon::Add, "Install")).clicked() {
                        action = Some(install);
                    }
                    if ui.add(Button::secondary(Icon::Play, run)).clicked() {
                        action = Some(play);
                    }
                } else {
                    if ui.add(Button::primary(Icon::Play, run)).clicked() {
                        action = Some(play);
                    }
                    if !review.app.installed
                        && ui.add(Button::secondary(Icon::Add, "Install")).clicked()
                    {
                        action = Some(install);
                    }
                }
                if can_update
                    && ui
                        .add(Button::quiet(Icon::Refresh, "Check and update"))
                        .clicked()
                {
                    action = Some(Action::Update(review.app.clone()));
                }
                let changed =
                    review.updates != review.app.updates || review.remember != review.app.approved;
                if changed
                    && ui
                        .add(Button::quiet(Icon::Check, "Save preferences"))
                        .clicked()
                {
                    action = Some(Action::Preferences(
                        review.app.clone(),
                        review.remember,
                        review.updates,
                    ));
                }
            });
        });
        if review.app.installed {
            ui.add_space(12.0);
            if review.removing {
                settings_card(
                    ui,
                    "Remove this installation?",
                    Some("ExeWiz removes the installed copy and its launcher."),
                    |ui| {
                        ui.horizontal_wrapped(|ui| {
                            if ui.add(Button::secondary(Icon::Trash, "Remove")).clicked() {
                                action = Some(Action::Remove(review.app.clone()));
                            }
                            if ui.add(Button::quiet(Icon::Close, "Cancel")).clicked() {
                                review.removing = false;
                            }
                        });
                    },
                );
            } else {
                ui.horizontal_wrapped(|ui| {
                    if ui
                        .add(Button::quiet(Icon::Back, "Back to library"))
                        .clicked()
                    {
                        back = true;
                    }
                    if ui.add(Button::quiet(Icon::Trash, "Remove…")).clicked() {
                        review.removing = true;
                    }
                });
            }
        }
        if let Some(action) = action {
            self.begin(ui.ctx().clone(), action);
        } else if back {
            self.page = Page::Library;
            self.load_library(ui.ctx().clone());
        }
    }

    fn settings(&mut self, ui: &mut Ui) {
        let result = settings_view(ui, &mut self.settings, SETTINGS_PAGES, |ui, _| {
            settings_card(
                ui,
                ".ewz and .ewiz files",
                Some("Register ExeWiz for your account to open packages with a double-click."),
                |ui| {
                    ui.horizontal_wrapped(|ui| {
                        let register = ui
                            .add(Button::primary(Icon::Link, "Enable double-click"))
                            .clicked();
                        let unregister = ui
                            .add(Button::quiet(Icon::Close, "Remove association"))
                            .clicked();
                        if register {
                            Some(Action::Register)
                        } else if unregister {
                            Some(Action::Unregister)
                        } else {
                            None
                        }
                    })
                    .inner
                },
            )
        })
        .flatten();
        if let Some(action) = result {
            self.begin(ui.ctx().clone(), action);
        }
    }
}

impl eframe::App for Desktop {
    fn logic(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if let Some(result) = self.job.as_ref().and_then(Job::poll) {
            self.job = None;
            self.finish_job(ctx, result);
        }
    }

    fn raw_input_hook(&mut self, ctx: &egui::Context, input: &mut egui::RawInput) {
        if !input.dropped_files.is_empty() && self.job.is_none() {
            let mut paths = input
                .dropped_files
                .iter()
                .filter_map(|file| file.path.as_ref())
                .filter(|path| is_package(path));
            match (paths.next(), paths.next()) {
                (Some(path), None) => self.open(ctx.clone(), path.clone(), false),
                _ => self.notice = Some((true, "Drop one ExeWiz package at a time.".to_owned())),
            }
        }
    }

    fn ui(&mut self, root: &mut Ui, window: &mut eframe::Frame) {
        if self.job.is_none() {
            if root.input_mut(|input| input.consume_key(Modifiers::COMMAND, Key::O)) {
                self.open_picker(root.ctx().clone(), window);
            }
            if root.input_mut(|input| input.consume_key(Modifiers::COMMAND, Key::Comma)) {
                self.page = Page::Settings;
                self.notice = None;
            }
        }
        self.header(root, window);
        let palette = wiz_ui::palette(root.ctx());
        if self.page == Page::Pack {
            egui::Panel::bottom("pack-actions")
                .resizable(false)
                .frame(
                    Frame::new()
                        .fill(palette.panel)
                        .inner_margin(Margin::symmetric(20, 12)),
                )
                .show_inside(root, |ui| {
                    let clicked = ui
                        .add_enabled_ui(self.job.is_none(), |ui| self.packager.actions(ui, window))
                        .inner;
                    match clicked {
                        Some(Action::Open(path, direct)) => {
                            self.open(ui.ctx().clone(), path, direct)
                        }
                        Some(action) => self.begin(ui.ctx().clone(), action),
                        None => (),
                    }
                });
        }
        egui::CentralPanel::default()
            .frame(Frame::new().fill(palette.bg).inner_margin(Margin::same(20)))
            .show_inside(root, |ui| {
                if let Some(job) = &self.job {
                    ui.label(job.label);
                    wiz_ui::activity_bar(ui);
                    ui.add_space(14.0);
                    if self.page == Page::Review && self.review.is_none() {
                        return;
                    }
                }
                if let Some((error, notice)) = &self.notice {
                    let color = if *error {
                        ui.visuals().error_fg_color
                    } else {
                        palette.accent
                    };
                    egui::ScrollArea::vertical()
                        .id_salt("activity-output")
                        .max_height(136.0)
                        .show(ui, |ui| ui.label(RichText::new(notice).color(color)));
                    ui.add_space(12.0);
                }
                if self.page == Page::Settings {
                    ui.add_enabled_ui(self.job.is_none(), |ui| self.settings(ui));
                } else {
                    egui::ScrollArea::vertical()
                        .id_salt(self.page as u8)
                        .show(ui, |ui| {
                            ui.spacing_mut().item_spacing = vec2(8.0, 8.0);
                            ui.add_enabled_ui(self.job.is_none(), |ui| match self.page {
                                Page::Make => self.make(ui),
                                Page::Library => self.library(ui, window),
                                Page::Review => self.review(ui),
                                Page::Pack => self.packager.ui(ui, window),
                                Page::Doctor => self.doctor(ui, window),
                                Page::Settings => unreachable!(),
                            });
                        });
                }
            });
    }
}

fn heading(ui: &mut Ui, title: &str, description: &str) {
    let palette = wiz_ui::palette(ui.ctx());
    ui.label(wiz_ui::fonts::weight(ui.ctx(), title, wiz_ui::fonts::HEADING).size(26.0));
    ui.label(RichText::new(description).color(palette.muted));
    ui.add_space(10.0);
}

fn code_value(ui: &mut Ui, value: &str) {
    ui.add(
        egui::Label::new(RichText::new(value).monospace().size(12.0))
            .wrap_mode(egui::TextWrapMode::Wrap),
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn library_and_open_package_have_separate_hit_areas() {
        let context = egui::Context::default();
        wiz_ui::configure_product_local(&context, PRODUCT);
        let mut desktop = Desktop {
            page: Page::Library,
            ..Default::default()
        };
        let frame = eframe::Frame::_new_kittest();
        for width in [490, 571, 572, 640, 641, 642, 700, 732, 740, 810, 980] {
            let output = context.run_ui(
                egui::RawInput {
                    screen_rect: Some(egui::Rect::from_min_size(
                        egui::Pos2::ZERO,
                        vec2(width as f32, 420.0),
                    )),
                    ..Default::default()
                },
                |ui| desktop.header(ui, &frame),
            );
            // With no hover, only the selected Library tab and the Open action have a fill.
            let controls: Vec<_> = output
                .shapes
                .iter()
                .filter_map(|s| match &s.shape {
                    egui::Shape::Rect(r)
                        if r.rect.height() == wiz_ui::CONTROL_HEIGHT
                            && r.fill != egui::Color32::TRANSPARENT =>
                    {
                        Some(r.rect)
                    }
                    _ => None,
                })
                .collect();
            assert_eq!(controls.len(), 2, "{width}: {controls:?}");
            assert!(
                controls[0].right() < controls[1].left(),
                "{width}: {controls:?}"
            );
        }
    }
}
