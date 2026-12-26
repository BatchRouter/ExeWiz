mod graphics;
mod model;
mod trial;

use eframe::egui::{self, Align2, Color32, FontId, Key, Rect, ViewportCommand, vec2};
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};
use std::time::Instant;

struct Orbit {
    tally: model::Tally,
    scene: graphics::Scene,
    opened: Instant,
    trial: Option<trial::Trial>,
    auto: bool,
    success: Arc<AtomicBool>,
}

const ACCENT: Color32 = Color32::from_rgb(113, 225, 222);
const INK: Color32 = Color32::from_rgb(236, 245, 255);
const DIM: Color32 = Color32::from_rgb(163, 188, 219);
const PANEL: Color32 = Color32::from_rgb(26, 35, 57);

fn button(ui: &mut egui::Ui, area: Rect, name: &str, key: Key, primary: bool) -> bool {
    let text =
        egui::RichText::new(name)
            .size(18.)
            .color(if primary { Color32::BLACK } else { INK });
    let fill = if primary {
        ACCENT
    } else {
        Color32::from_rgb(52, 71, 107)
    };
    ui.put(area, egui::Button::new(text).fill(fill).corner_radius(8.))
        .clicked()
        || ui.input(|i| i.key_pressed(key))
}

impl eframe::App for Orbit {
    fn ui(&mut self, ui: &mut egui::Ui, _: &mut eframe::Frame) {
        let now = self.opened.elapsed().as_secs_f64();
        let bounds = ui.max_rect();
        let (w, h) = (bounds.width(), bounds.height());
        let right = w - 394.;
        let rect = |x, y, w, h| Rect::from_min_size(bounds.min + vec2(x, y), vec2(w, h));
        let painter = ui.painter().clone();
        let label = |x, y, text: &str, size, color| {
            painter.text(
                bounds.min + vec2(x, y),
                Align2::LEFT_TOP,
                text,
                FontId::proportional(size),
                color,
            );
        };
        painter.rect_filled(bounds, 0., Color32::from_rgb(10, 17, 31));
        label(32., 22., "Orbit Lab", 36., INK);
        label(220., 36., "RUST   /   NATIVE", 16., ACCENT);
        let busy = self.trial.as_ref().is_some_and(|t| t.result.is_none());
        let name = if busy {
            "Measuring…"
        } else {
            "Run all tests"
        };
        if (button(ui, rect(w - 222., 24., 190., 46.), name, Key::T, true)
            || self.auto && self.trial.is_none() && now > 0.4)
            && !busy
        {
            self.trial = Some(trial::Trial::start(now));
        }
        let shape = rect(32., 92., right - 52., h - 194.);
        let track = rect(right + 16., 350., 330., h - 470.);
        for panel in [
            shape,
            rect(right, 92., 362., 180.),
            rect(right, 292., 362., h - 394.),
        ] {
            painter.rect_filled(panel, 14., PANEL);
        }
        label(right + 20., 108., "TALLY", 16., DIM);
        label(
            right + 20.,
            132.,
            &format!("{} / {}", self.tally.count, self.tally.limit),
            42.,
            INK,
        );
        if button(
            ui,
            rect(right + 20., 204., 100., 46.),
            "Add",
            Key::ArrowRight,
            false,
        ) {
            self.tally.add();
        }
        if button(
            ui,
            rect(right + 131., 204., 100., 46.),
            "Undo",
            Key::ArrowLeft,
            false,
        ) {
            self.tally.undo();
        }
        if button(
            ui,
            rect(right + 242., 204., 100., 46.),
            "Reset",
            Key::R,
            false,
        ) {
            self.tally.reset();
        }
        label(right + 20., 310., "MOTION", 16., DIM);
        let motion = model::Motion::at(now);
        label(
            52.,
            110.,
            &format!("MORPH   {:.0}%", 100. * motion.morph),
            16.,
            ACCENT,
        );
        label(
            52.,
            h - 148.,
            &format!(
                "{now:.1} s    /    {:.0} FPS",
                1. / ui.input(|i| i.stable_dt).max(0.001)
            ),
            18.,
            DIM,
        );
        self.scene.draw(ui, shape, track, motion);
        label(
            32.,
            h - 80.,
            &format!("OpenGL    {}", self.scene.renderer),
            16.,
            DIM,
        );
        if let Some(trial) = self.trial.as_mut() {
            trial.tick(ui, now, [shape.shrink2(vec2(8., 56.)), track]);
        }
        if let Some((passed, metrics)) = self.trial.as_ref().and_then(|t| t.result.as_ref()) {
            label(32., h - 48., metrics, 18., INK);
            label(
                right,
                h - 48.,
                &format!("{passed} passed    {} failed    0 untested", 4 - passed),
                18.,
                ACCENT,
            );
            if self.auto {
                self.success.store(*passed == 4, Ordering::Relaxed);
                ui.ctx().send_viewport_cmd(ViewportCommand::Close);
            }
        } else {
            label(
                32.,
                h - 48.,
                "Right to add    Left to undo    R to reset    T to test",
                18.,
                INK,
            );
            label(
                right,
                h - 48.,
                "0 passed    0 failed    4 untested",
                18.,
                DIM,
            );
        }
        if ui.input(|i| i.key_pressed(Key::Escape)) {
            ui.ctx().send_viewport_cmd(ViewportCommand::Close);
        }
        ui.ctx().request_repaint();
    }

    fn on_exit(&mut self, gl: Option<&eframe::glow::Context>) {
        if let Some(gl) = gl {
            self.scene.destroy(gl);
        }
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let tally = model::Tally::from_settings(include_str!("../assets/limit.txt"))
        .ok_or("Invalid assets/limit.txt")?;
    let auto = std::env::args().nth(1).as_deref() == Some("--check");
    let success = Arc::new(AtomicBool::new(false));
    let outcome = Arc::clone(&success);
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_inner_size([1120., 760.])
            .with_min_inner_size([920., 660.]),
        renderer: eframe::Renderer::Glow,
        ..Default::default()
    };
    eframe::run_native(
        "Orbit Lab - Rust",
        options,
        Box::new(move |cc| {
            let scene = graphics::Scene::new(cc)?;
            println!("OpenGL renderer: {}", scene.renderer);
            Ok(Box::new(Orbit {
                tally,
                scene,
                opened: Instant::now(),
                trial: None,
                auto,
                success,
            }))
        }),
    )?;
    if auto && !outcome.load(Ordering::Relaxed) {
        return Err("Graphics checks failed or interrupted".into());
    }
    Ok(())
}
