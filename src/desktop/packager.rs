use std::path::{Path, PathBuf};

use eframe::egui::{self, RichText, Ui};
use exewiz::{Recipe, Source};
use wiz_ui::settings::settings_card;
use wiz_ui::{Button, Icon};

use crate::{heading, job::Action};

use exewiz::package::{NATIVE_TARGETS, PACKAGE_EXTENSIONS, PRIMARY_EXTENSION, is_package};

#[derive(Clone, Copy, PartialEq, Eq, Default)]
enum Kind {
    #[default]
    Web,
    Lua,
    Wasi,
    Native,
}

fn default_entry(target: &str) -> &str {
    match target {
        "web" => "index.html",
        "lua" => "main.lua",
        "wasi" => "main.wasm",
        _ => "",
    }
}

struct Input {
    target: &'static str,
    folder: String,
    entry: String,
}

impl Input {
    fn new(target: &'static str) -> Self {
        Self {
            target,
            folder: String::new(),
            entry: default_entry(target).to_owned(),
        }
    }

    fn source(&self) -> Source {
        Source {
            target: self.target.to_owned(),
            root: PathBuf::from(self.folder.trim()),
            entry: self.entry.trim().replace('\\', "/"),
        }
    }
}

pub struct Packager {
    kind: Kind,
    name: String,
    custom_id: String,
    version: String,
    mode: &'static str,
    update: String,
    sign: bool,
    zipwiz: bool,
    web: Input,
    lua: Input,
    wasi: Input,
    native: Vec<Input>,
    pub checked: Option<Vec<String>>,
    pub output: Option<PathBuf>,
}

impl Default for Packager {
    fn default() -> Self {
        Self {
            kind: Kind::Web,
            name: String::new(),
            custom_id: String::new(),
            version: "1.0.0".to_owned(),
            mode: "run",
            update: String::new(),
            sign: false,
            zipwiz: false,
            web: Input::new("web"),
            lua: Input::new("lua"),
            wasi: Input::new("wasi"),
            native: NATIVE_TARGETS.into_iter().map(Input::new).collect(),
            checked: None,
            output: None,
        }
    }
}

impl Packager {
    pub fn ui(&mut self, ui: &mut Ui, window: &eframe::Frame) {
        heading(
            ui,
            "Create a package",
            "Choose a portable app folder or add your native builds.",
        );
        let mut changed = false;
        ui.horizontal_wrapped(|ui| {
            changed |=
                wiz_ui::radio_value(ui, &mut self.kind, Kind::Web, "Browser game or app").changed();
            changed |= wiz_ui::radio_value(ui, &mut self.kind, Kind::Lua, "Lua script").changed();
            changed |=
                wiz_ui::radio_value(ui, &mut self.kind, Kind::Wasi, "WASI program").changed();
            changed |=
                wiz_ui::radio_value(ui, &mut self.kind, Kind::Native, "Native builds").changed();
        });
        ui.add_space(4.0);
        let id_hint = app_id(&self.name);
        settings_card(ui, "App details", None, |ui| {
            changed |= text_field(ui, "Display name", &mut self.name, "My Game", 390.0);
            ui.horizontal_wrapped(|ui| {
                changed |= text_field(ui, "Version", &mut self.version, "1.0.0", 120.0);
                ui.vertical(|ui| {
                    ui.label("Default action");
                    ui.horizontal_wrapped(|ui| {
                        changed |= wiz_ui::radio_value(ui, &mut self.mode, "run", "Run").changed();
                        changed |=
                            wiz_ui::radio_value(ui, &mut self.mode, "install", "Install").changed();
                    });
                });
            });
            egui::CollapsingHeader::new("Package ID and updates")
                .show(ui, |ui| {
                    changed |= text_field(ui, "App ID", &mut self.custom_id, &id_hint, 340.0);
                    changed |= text_field(ui, "Update source", &mut self.update, "https://example.com/my-game.ewz", 410.0);
                    let can_choose_sign = self.update.trim().is_empty();
                    ui.add_enabled_ui(can_choose_sign, |ui| {
                        changed |= wiz_ui::checkbox(ui, &mut self.sign, "Sign using this computer's publishing key").changed();
                    });
                    if !can_choose_sign {
                        ui.label("Updates require a signature. Publish later versions at the same address using the same key.");
                    }
                });
        });

        match self.kind {
            Kind::Web | Kind::Lua | Kind::Wasi => {
                let (title, tip, source) = match self.kind {
                    Kind::Web => (
                        "Browser files",
                        "Include only files you want to share. Test index.html offline first.",
                        &mut self.web,
                    ),
                    Kind::Lua => (
                        "Lua files",
                        "Select a folder with the UTF-8 Lua script. Test it using the ExeWiz Lua runtime.",
                        &mut self.lua,
                    ),
                    Kind::Wasi => (
                        "WASI files",
                        "Select a folder with a compiled WASI Preview 1 command module.",
                        &mut self.wasi,
                    ),
                    Kind::Native => unreachable!(),
                };
                settings_card(ui, title, Some(tip), |ui| {
                    let (source_changed, folder_picked) = source_fields(ui, window, source);
                    changed |= source_changed;
                    if folder_picked
                        && self.name.is_empty()
                        && let Some(name) = Path::new(&source.folder)
                            .file_name()
                            .and_then(|name| name.to_str())
                    {
                        self.name = name.to_owned();
                    }
                });
            }
            Kind::Native => {
                settings_card(
                    ui,
                    "Six required builds · x64 and ARM64",
                    Some(
                        "Use one folder per target. The two Mac targets may share a universal .app.",
                    ),
                    |ui| {
                        for input in &mut self.native {
                            changed |= source_row(ui, window, input);
                        }
                    },
                );
            }
        }

        if changed {
            self.checked = None;
            self.output = None;
        }
        ui.add_space(10.0);
        if let Some(targets) = &self.checked {
            let platform = target_list(targets);
            settings_card(ui, "Coverage check passed", Some(&platform), |ui| {
                ui.label("This verifies the files and target coverage. Run the package on each platform you plan to support.");
            });
        }
    }

    fn compression_control(&mut self, ui: &mut Ui) -> egui::Response {
        let response = wiz_ui::checkbox(ui, &mut self.zipwiz, "Try ZipWiz compression");
        let palette = wiz_ui::palette(ui.ctx());
        ui.label(
            RichText::new("The finished build shows the required launcher version.")
                .color(palette.muted),
        );
        response
    }

    pub fn actions(&mut self, ui: &mut Ui, window: &eframe::Frame) -> Option<Action> {
        let mut action = None;
        let _ = self.compression_control(ui);
        ui.add_space(6.0);
        ui.horizontal_wrapped(|ui| {
            if ui
                .add(Button::secondary(Icon::Check, "Check coverage"))
                .clicked()
            {
                self.checked = None;
                action = Some(Action::Check(self.recipe()));
            }
            let valid = self.checked.is_some();
            if ui
                .add_enabled(valid, Button::primary(Icon::Archive, "Create .ewz…"))
                .on_disabled_hover_text("Check platform coverage first.")
                .clicked()
            {
                let recipe = self.recipe();
                let default_name = format!(
                    "{}-{}.{PRIMARY_EXTENSION}",
                    app_id(&recipe.name),
                    recipe.version
                );
                if let Some(mut output) = rfd::FileDialog::new()
                    .set_parent(window)
                    .add_filter("ExeWiz packages", &PACKAGE_EXTENSIONS)
                    .set_file_name(default_name)
                    .save_file()
                {
                    if !is_package(&output) {
                        output.set_extension(PRIMARY_EXTENSION);
                    }
                    let sign = self.sign || recipe.update.is_some();
                    action = Some(Action::Pack {
                        recipe,
                        path: output,
                        sign,
                        zipwiz: self.zipwiz,
                    });
                }
            }
            if let Some(path) = &self.output
                && ui.add(Button::quiet(Icon::Open, "Open package")).clicked()
            {
                action = Some(Action::Open(path.clone(), false));
            } else if valid && self.output.is_none() {
                ui.label("Checks passed");
            }
            if ui
                .add(Button::quiet(Icon::Test, "Diagnose draft"))
                .clicked()
            {
                action = Some(Action::DoctorDraft(self.recipe()));
            }
        });
        action
    }

    fn recipe(&self) -> Recipe {
        let sources = match self.kind {
            Kind::Web => vec![self.web.source()],
            Kind::Lua => vec![self.lua.source()],
            Kind::Wasi => vec![self.wasi.source()],
            Kind::Native => self
                .native
                .iter()
                .filter(|source| {
                    !source.folder.trim().is_empty() || !source.entry.trim().is_empty()
                })
                .map(Input::source)
                .collect(),
        };
        let id = if self.custom_id.trim().is_empty() {
            app_id(&self.name)
        } else {
            self.custom_id.trim().to_owned()
        };
        Recipe {
            id,
            name: self.name.trim().to_owned(),
            version: self.version.trim().to_owned(),
            mode: self.mode.to_owned(),
            update: (!self.update.trim().is_empty()).then(|| self.update.trim().to_owned()),
            sources,
        }
    }
}

fn source_row(ui: &mut Ui, window: &eframe::Frame, input: &mut Input) -> bool {
    ui.push_id(input.target, |ui| {
        let palette = wiz_ui::palette(ui.ctx());
        ui.label(
            RichText::new(target_label(input.target))
                .color(palette.accent)
                .strong(),
        );
        let (changed, _) = source_fields(ui, window, input);
        ui.add_space(6.0);
        changed
    })
    .inner
}

fn source_fields(ui: &mut Ui, window: &eframe::Frame, input: &mut Input) -> (bool, bool) {
    let mut changed = false;
    let mut folder_picked = false;
    ui.label("Build folder");
    ui.horizontal_wrapped(|ui| {
        changed |= ui
            .add_sized(
                [
                    ui.available_width().clamp(130.0, 360.0),
                    wiz_ui::CONTROL_HEIGHT,
                ],
                wiz_ui::text_edit(ui, &mut input.folder)
                    .hint_text("Directory with the files to include"),
            )
            .changed();
        if ui.add(Button::secondary(Icon::Folder, "Browse…")).clicked()
            && let Some(path) = rfd::FileDialog::new().set_parent(window).pick_folder()
        {
            input.folder = path.display().to_string();
            changed = true;
            folder_picked = true;
        }
    });
    let hint = if exewiz::package::is_portable_target(input.target) {
        default_entry(input.target)
    } else if input.target.starts_with("windows") {
        "app.exe"
    } else if input.target.starts_with("macos") {
        "MyApp.app"
    } else {
        "app"
    };
    let entry_changed = text_field(
        ui,
        "Start file inside this folder",
        &mut input.entry,
        hint,
        300.0,
    );
    (changed || entry_changed, folder_picked)
}

fn text_field(ui: &mut Ui, name: &str, value: &mut String, hint: &str, width: f32) -> bool {
    let label = ui.label(name);
    ui.add_sized(
        [ui.available_width().min(width), wiz_ui::CONTROL_HEIGHT],
        wiz_ui::text_edit(ui, value).hint_text(hint),
    )
    .labelled_by(label.id)
    .changed()
}

fn app_id(name: &str) -> String {
    let slug = name
        .split(|c: char| !c.is_ascii_alphanumeric())
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join("-")
        .to_ascii_lowercase();
    let safe = slug.chars().take(78).collect::<String>();
    let safe = safe.trim_end_matches('-');
    if safe.is_empty() {
        "my-app".to_owned()
    } else {
        safe.to_owned()
    }
}

pub fn target_label(target: &str) -> &str {
    match target {
        "web" => "Browser on Windows, Linux and macOS",
        "lua" => "Lua on Windows, Linux and macOS",
        "wasi" => "WASI on Windows, Linux and macOS",
        "windows-x64" => "Windows x64",
        "windows-arm64" => "Windows ARM64",
        "linux-x64" => "Linux x64",
        "linux-arm64" => "Linux ARM64",
        "macos-x64" => "Mac with Intel",
        "macos-arm64" => "Mac with Apple silicon",
        other => other,
    }
}

pub fn target_list(targets: &[String]) -> String {
    targets
        .iter()
        .map(|target| target_label(target))
        .collect::<Vec<_>>()
        .join(" · ")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compression_control_starts_off_and_accepts_space() {
        let context = egui::Context::default();
        wiz_ui::configure_product_local(&context, crate::PRODUCT_PALETTE);
        let mut draft = Packager::default();
        assert!(!draft.zipwiz);
        let mut frame = |events| {
            let mut response = None;
            let _output = context.run_ui(
                egui::RawInput {
                    screen_rect: Some(egui::Rect::from_min_size(
                        egui::Pos2::ZERO,
                        egui::vec2(490.0, 420.0),
                    )),
                    events,
                    ..Default::default()
                },
                |ui| response = Some(draft.compression_control(ui)),
            );
            response.unwrap()
        };
        let response = frame(vec![]);
        assert!(!response.changed());
        assert!(response.rect.right() <= 490.0);
        response.request_focus();
        assert!(frame(vec![]).has_focus());
        let events = [true, false].map(|pressed| egui::Event::Key {
            key: egui::Key::Space,
            physical_key: None,
            pressed,
            repeat: false,
            modifiers: egui::Modifiers::NONE,
        });
        assert!(frame(events.to_vec()).changed());
        assert!(draft.zipwiz);
    }

    #[test]
    fn derives_a_filename_safe_id() {
        assert_eq!(app_id(" My Game: 2026! "), "my-game-2026");
        assert_eq!(app_id("🎮"), "my-app");
        assert!(app_id(&"X".repeat(240)).len() <= 78);
    }

    #[test]
    fn portable_modes_use_separate_entry_fields() {
        let mut draft = Packager {
            kind: Kind::Lua,
            ..Default::default()
        };
        draft.lua.folder = "lua-build".to_owned();
        let lua = draft.recipe();
        assert_eq!(lua.sources[0].target, "lua");
        assert_eq!(lua.sources[0].entry, "main.lua");
        assert_eq!(lua.sources[0].root, Path::new("lua-build"));
        draft.kind = Kind::Wasi;
        let wasi = draft.recipe();
        assert_eq!(wasi.sources[0].target, "wasi");
        assert_eq!(wasi.sources[0].entry, "main.wasm");
        assert!(wasi.sources[0].root.as_os_str().is_empty());
    }

    #[test]
    fn native_recipe_includes_only_targets_with_input() {
        let mut draft = Packager {
            kind: Kind::Native,
            ..Default::default()
        };
        assert!(draft.recipe().sources.is_empty());
        draft.native[0].folder = "windows-x64".to_owned();
        draft.native[5].folder = "linux-arm".to_owned();
        assert_eq!(draft.recipe().sources.len(), 2);
        assert_eq!(draft.recipe().sources[0].target, "windows-x64");
        assert_eq!(draft.recipe().sources[1].target, "linux-arm64");
    }
}
