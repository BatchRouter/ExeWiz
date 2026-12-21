use super::App;
use crate::sdk;
use anyhow::{Result, ensure};
use eframe::egui::{self, Frame, Key, Margin, RichText, Ui, ViewportCommand};
use wiz_ui::{Button, Icon, Product};

struct Tally {
    app: App,
    count: u16,
    error: Option<String>,
}

pub(super) fn open(app: App) -> Result<()> {
    let count = sdk::read_save(&app.env, "tally")?
        .as_deref()
        .unwrap_or("0")
        .parse()?;
    ensure!(count <= 999, "Saved tally is out of range");
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([430.0, 340.0])
            .with_min_inner_size([380.0, 320.0]),
        ..Default::default()
    };
    eframe::run_native(
        "Tally",
        options,
        Box::new(move |cc| {
            wiz_ui::configure_product(&cc.egui_ctx, Product::ExeWiz);
            Ok(Box::new(Tally {
                app,
                count,
                error: None,
            }))
        }),
    )
    .map_err(|e| anyhow::anyhow!("Could not open Tally: {e}"))
}

impl Tally {
    fn apply(&mut self, action: &str) -> Result<()> {
        let next = self.app.step(self.count, action)?;
        sdk::write_save(&self.app.env, "tally", &next.to_string())?;
        self.count = next;
        Ok(())
    }
}

impl eframe::App for Tally {
    fn ui(&mut self, root: &mut Ui, _: &mut eframe::Frame) {
        let palette = wiz_ui::palette(root.ctx());
        if root.input(|i| i.key_pressed(Key::Escape)) {
            root.ctx().send_viewport_cmd(ViewportCommand::Close);
        }
        egui::Panel::top("tally-header")
            .exact_size(54.0)
            .frame(
                Frame::new()
                    .fill(palette.panel)
                    .inner_margin(Margin::symmetric(18, 0)),
            )
            .show_inside(root, |ui| {
                ui.horizontal_centered(|ui| {
                    wiz_ui::mark::show(ui, Product::ExeWiz, 32.0);
                    ui.label(
                        wiz_ui::fonts::weight(ui.ctx(), "Tally", wiz_ui::fonts::BRAND).size(18.0),
                    );
                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        ui.label(RichText::new("ExeWiz SDK").color(palette.muted));
                    });
                });
            });
        egui::CentralPanel::default()
            .frame(Frame::new().fill(palette.bg).inner_margin(Margin::same(18)))
            .show_inside(root, |ui| {
                ui.vertical_centered(|ui| {
                    ui.add_space(6.0);
                    ui.label(RichText::new("Current count").color(palette.muted));
                    ui.label(
                        wiz_ui::fonts::weight(
                            ui.ctx(),
                            self.count.to_string(),
                            wiz_ui::fonts::BRAND,
                        )
                        .size(72.0)
                        .color(palette.accent),
                    );
                    ui.add_space(14.0);
                    ui.horizontal(|ui| {
                        ui.spacing_mut().item_spacing.x = 8.0;
                        let width = (ui.available_width() - 16.0) / 3.0;
                        let mut event = None;
                        for (button, key, action) in [
                            (
                                Button::secondary(Icon::Back, "Undo"),
                                Key::ArrowLeft,
                                "undo",
                            ),
                            (Button::primary(Icon::Plus, "Add"), Key::ArrowRight, "add"),
                            (Button::secondary(Icon::Refresh, "Reset"), Key::R, "reset"),
                        ] {
                            if ui.add_sized([width, 36.0], button).clicked()
                                || ui.input(|i| i.key_pressed(key) && i.modifiers.is_none())
                            {
                                event = Some(action);
                            }
                        }
                        if let Some(action) = event {
                            self.error = self.apply(action).err().map(|e| e.to_string());
                            ui.ctx().request_repaint();
                        }
                    });
                    ui.add_space(16.0);
                    if let Some(error) = &self.error {
                        ui.colored_label(ui.visuals().error_fg_color, error);
                    } else {
                        ui.label(
                            RichText::new("← Undo     → Add     R Reset").color(palette.muted),
                        );
                    }
                });
            });
    }
}
