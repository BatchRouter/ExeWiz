use super::{
    App, Report, exercise,
    render::{Scene, Shader},
};
use anyhow::{Context, Result, ensure};
use eframe::egui::{self, Color32, Frame, Key, Margin, Rect, RichText, Ui, ViewportCommand, vec2};
use std::{
    path::PathBuf,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    thread::JoinHandle,
    time::Instant,
};
use wiz_ui::{Button, Icon, Product};

const LOOP_SECONDS: f64 = 6.2;
const READBACK_LIMIT: f64 = 30.;
const SAMPLE_COUNT: usize = 4;

fn sampling_complete(seconds: f64, frames: usize, samples: usize) -> bool {
    seconds >= READBACK_LIMIT
        || (seconds >= LOOP_SECONDS && frames >= SAMPLE_COUNT && samples == SAMPLE_COUNT)
}

struct Run {
    start: Instant,
    last: Instant,
    frames: Vec<f64>,
    samples: Vec<[(u64, u8); 2]>,
    requested: usize,
    worker: JoinHandle<Report>,
}

struct Lab {
    app: Arc<App>,
    count: u16,
    shader: Result<Shader, String>,
    scene: Scene,
    opened: Instant,
    run: Option<Run>,
    result: Report,
    destination: Option<PathBuf>,
    auto: bool,
    done: Arc<AtomicBool>,
    message: String,
    filter: String,
    area: &'static str,
    only_open: bool,
    last_path: Option<PathBuf>,
    pause: Option<f32>,
}

pub(super) fn open(app: App, auto: bool, report: Option<PathBuf>) -> Result<()> {
    let count = app.count()?;
    let result = Report::new(&app)?;
    let done = Arc::new(AtomicBool::new(false));
    let outcome = done.clone();
    let options = eframe::NativeOptions {
        viewport: wiz_ui::frameless(egui::ViewportBuilder::default())
            .with_inner_size([1120., 804.])
            .with_min_inner_size([820., 630.]),
        renderer: eframe::Renderer::Glow,
        ..Default::default()
    };
    eframe::run_native(
        "ExeWiz • Platform tests",
        options,
        Box::new(move |cc| {
            wiz_ui::configure_product(&cc.egui_ctx, Product::ExeWiz);
            let gl = cc.gl.as_deref().context("OpenGL unavailable")?;
            let shader = Shader::new(gl).map_err(|e| e.to_string());
            Ok(Box::new(Lab {
                app: Arc::new(app),
                count,
                shader,
                scene: Scene::new(&cc.egui_ctx)?,
                opened: Instant::now(),
                run: None,
                result,
                destination: report,
                auto,
                done,
                message: String::new(),
                filter: String::new(),
                area: "All areas",
                only_open: false,
                last_path: None,
                pause: None,
            }))
        }),
    )
    .map_err(|e| anyhow::anyhow!("Could not open platform tests: {e}"))?;
    ensure!(
        !auto || outcome.load(Ordering::Acquire),
        "Automated window run failed or was closed early"
    );
    Ok(())
}

fn sample(image: &egui::ColorImage, rect: Rect, scale: f32) -> (u64, u8) {
    let mut hash = 0xcbf29ce484222325u64;
    let (mut lo, mut hi) = (255, 0);
    for y in 1..24 {
        for x in 1..32 {
            let pixel = rect.min
                + vec2(
                    rect.width() * x as f32 / 32.,
                    rect.height() * y as f32 / 24.,
                );
            let Some(c) = image
                .pixels
                .get(((pixel.y * scale) as usize) * image.width() + (pixel.x * scale) as usize)
            else {
                continue;
            };
            let l = ((u16::from(c.r()) + u16::from(c.g()) + u16::from(c.b())) / 3) as u8;
            lo = lo.min(l);
            hi = hi.max(l);
            // Preserve channel order. Brightness alone misses e.g. red/blue swaps.
            for channel in [c.r(), c.g(), c.b()] {
                hash = (hash ^ u64::from(channel)).wrapping_mul(0x100000001b3);
            }
        }
    }
    (hash, hi.saturating_sub(lo))
}

impl Lab {
    fn start(&mut self) -> Result<()> {
        if self.run.is_some() {
            return Ok(());
        }
        self.pause = None;
        self.message.clear();
        self.last_path = None;
        self.result = Report::new(&self.app)?;
        let app = self.app.clone();
        let mut report = self.result.clone();
        let start = Instant::now();
        self.opened = start;
        self.run = Some(Run {
            start,
            last: start,
            frames: vec![],
            samples: vec![],
            requested: 0,
            worker: std::thread::spawn(move || {
                exercise(&app, &mut report);
                report
            }),
        });
        Ok(())
    }

    fn tick(&mut self, ui: &Ui, rects: [Rect; 2]) -> Result<()> {
        let Some(run) = &mut self.run else {
            return Ok(());
        };
        let now = Instant::now();
        let elapsed = now.duration_since(run.start).as_secs_f64();
        if run.last != run.start {
            run.frames
                .push(now.duration_since(run.last).as_secs_f64() * 1000.);
        }
        run.last = now;
        if run.samples.len() < run.requested
            && let Some(img) = ui.input(|i| {
                i.events.iter().find_map(|e| {
                    if let egui::Event::Screenshot { image, .. } = e {
                        Some(image.clone())
                    } else {
                        None
                    }
                })
            })
        {
            let ppp = ui.ctx().pixels_per_point();
            // Exclude the independently animated birds. A frozen PNG scene
            // must fail even while the overlay continues to move.
            let mut landscape = rects[1];
            landscape.set_top(landscape.center().y);
            run.samples
                .push([sample(&img, rects[0], ppp), sample(&img, landscape, ppp)]);
        }
        // Keep at most one readback in flight. Under load a single frame
        // can take longer than the interval between scheduled samples.
        if run.requested < SAMPLE_COUNT
            && run.requested == run.samples.len()
            && elapsed < READBACK_LIMIT
            && elapsed > 0.25 + run.requested as f64 * 1.65
        {
            run.requested += 1;
            ui.ctx()
                .send_viewport_cmd(ViewportCommand::Screenshot(Default::default()));
        }
        if !sampling_complete(elapsed, run.frames.len(), run.samples.len())
            || !run.worker.is_finished()
        {
            return Ok(());
        }
        let run = self.run.take().unwrap();
        let mut result = run
            .worker
            .join()
            .map_err(|_| anyhow::anyhow!("Test worker stopped"))?;
        let mut intervals = run.frames.clone();
        intervals.sort_by(f64::total_cmp);
        let percentile = |p: f64| {
            intervals
                .get(((intervals.len() as f64 * p).ceil() as usize).saturating_sub(1))
                .copied()
                .unwrap_or_default()
        };
        let fps = run.frames.len() as f64 * 1000. / run.frames.iter().sum::<f64>().max(1.);
        let driver = self
            .shader
            .as_ref()
            .map(|s| format!("{} • {}", s.renderer, s.version))
            .map_err(|s| anyhow::anyhow!("{s}"));
        result.record("G01", driver, 0.);
        for (index, id) in ["G02", "G03"].into_iter().enumerate() {
            let moving = run.samples.len() == SAMPLE_COUNT
                && run.samples.iter().all(|s| s[index].1 > 20)
                && run
                    .samples
                    .windows(2)
                    .all(|s| s[0][index].0 != s[1][index].0);
            let check = if moving && (index == 1 || self.shader.is_ok()) {
                Ok(format!(
                    "{} distinct framebuffer samples",
                    run.samples.len()
                ))
            } else {
                Err(anyhow::anyhow!("Missing, static or blank frames"))
            };
            result.record(id, check, elapsed * 1000.);
        }
        result.record(
            "G04",
            if intervals.len() >= SAMPLE_COUNT && run.samples.len() == SAMPLE_COUNT {
                Ok(format!("{fps:.1} FPS • p95 {:.1} ms", percentile(0.95)))
            } else {
                Err(anyhow::anyhow!("Too few frames"))
            },
            elapsed * 1000.,
        );
        result.graphics = Some(
            serde_json::json!({"frames":run.frames.len(),"seconds":elapsed,"fps":fps,
            "median_ms":percentile(0.5),"p95_ms":percentile(0.95),"over_33_ms":intervals.iter().filter(|v|**v>33.333).count(),
            "renderer":self.shader.as_ref().ok().map(|s|&s.renderer),"version":self.shader.as_ref().ok().map(|s|&s.version),
            "panel_points":[rects[0].width(),rects[0].height()],"pixels_per_point":ui.ctx().pixels_per_point(),
            "sample_fingerprints":run.samples,"frame_intervals_ms":run.frames}),
        );
        self.result = result;
        self.last_path = Some(self.result.save(&self.destination.take())?);
        self.done
            .store(self.result.count("fail") == 0, Ordering::Release);
        if self.auto {
            ui.ctx().send_viewport_cmd(ViewportCommand::Close);
        }
        Ok(())
    }

    fn panels(&mut self, ui: &mut Ui, t: f32) -> [Rect; 2] {
        let p = wiz_ui::palette(ui.ctx());
        let mut rects = [Rect::NOTHING; 2];
        ui.columns(3, |cols| {
            for (i, column) in cols.iter_mut().enumerate() {
                Frame::new()
                    .fill(p.panel)
                    .stroke(egui::Stroke::new(1_f32, p.line))
                    .corner_radius(10)
                    .inner_margin(Margin::same(12))
                    .show(column, |ui| {
                        ui.set_width(ui.available_width());
                        ui.horizontal(|ui| {
                            ui.label(
                                wiz_ui::fonts::weight(
                                    ui.ctx(),
                                    ["Shader", "Tally", "Image layers"][i],
                                    wiz_ui::fonts::BRAND,
                                )
                                .size(16.),
                            );
                            ui.with_layout(
                                egui::Layout::right_to_left(egui::Align::Center),
                                |ui| {
                                    ui.label(
                                        RichText::new(["OpenGL", self.app.language, "4 PNGs"][i])
                                            .color(p.muted)
                                            .size(13.),
                                    );
                                },
                            );
                        });
                        ui.add_space(6.);
                        if i == 1 {
                            ui.allocate_ui_with_layout(
                                vec2(ui.available_width(), 166.),
                                egui::Layout::top_down(egui::Align::Center),
                                |ui| {
                                    ui.set_min_height(166.);
                                    ui.add_space(9.);
                                    ui.label(RichText::new("Current count").color(p.muted));
                                    ui.label(
                                        wiz_ui::fonts::weight(
                                            ui.ctx(),
                                            self.count.to_string(),
                                            wiz_ui::fonts::BRAND,
                                        )
                                        .size(57.)
                                        .color(p.accent),
                                    );
                                    ui.add_space(10.);
                                    ui.horizontal(|ui| {
                                        let w = (ui.available_width()
                                            - 2. * ui.spacing().item_spacing.x)
                                            / 3.;
                                        for (btn, key, action) in [
                                            (
                                                Button::secondary(Icon::Back, "Undo"),
                                                Key::ArrowLeft,
                                                "undo",
                                            ),
                                            (
                                                Button::primary(Icon::Plus, "Add"),
                                                Key::ArrowRight,
                                                "add",
                                            ),
                                            (
                                                Button::secondary(Icon::Refresh, "Reset"),
                                                Key::R,
                                                "reset",
                                            ),
                                        ] {
                                            if ui.add_sized([w, 33.], btn).clicked()
                                                || (!ui.ctx().egui_wants_keyboard_input()
                                                    && ui.input(|a| {
                                                        a.key_pressed(key) && a.modifiers.is_none()
                                                    }))
                                            {
                                                match self.app.apply(self.count, action) {
                                                    Ok(n) => self.count = n,
                                                    Err(e) => self.message = e.to_string(),
                                                }
                                            }
                                        }
                                    });
                                },
                            );
                        } else {
                            let (rect, _) = ui.allocate_exact_size(
                                vec2(ui.available_width(), 166.),
                                egui::Sense::hover(),
                            );
                            if i == 0 {
                                rects[0] = rect;
                                match &self.shader {
                                    Ok(s) => s.draw(ui, rect, t),
                                    Err(e) => {
                                        ui.painter().text(
                                            rect.center(),
                                            egui::Align2::CENTER_CENTER,
                                            "Shader unavailable",
                                            egui::FontId::default(),
                                            ui.visuals().error_fg_color,
                                        );
                                        ui.label(e);
                                    }
                                }
                            } else {
                                rects[1] = rect;
                                self.scene.draw(ui, rect, t);
                            }
                        }
                    });
            }
        });
        rects
    }

    fn checklist(&mut self, ui: &mut Ui) {
        let p = wiz_ui::palette(ui.ctx());
        ui.horizontal(|ui| {
            ui.label(
                wiz_ui::fonts::weight(ui.ctx(), "Test checklist", wiz_ui::fonts::BRAND).size(18.),
            );
            ui.add_space(8.);
            egui::ComboBox::from_id_salt("area")
                .selected_text(self.area)
                .show_ui(ui, |ui| {
                    for area in [
                        "All areas",
                        "Build",
                        "Logic",
                        "Storage",
                        "Process",
                        "Network",
                        "Graphics",
                        "Media",
                        "Desktop",
                        "Release",
                    ] {
                        ui.selectable_value(&mut self.area, area, area);
                    }
                });
            ui.add(
                egui::TextEdit::singleline(&mut self.filter)
                    .hint_text("Find a test")
                    .desired_width(155.),
            );
            ui.checkbox(&mut self.only_open, "Outstanding only");
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                ui.label(
                    RichText::new(format!("{} checks", self.result.cases.len())).color(p.muted),
                );
            });
        });
        ui.add_space(6.);
        let query = self.filter.to_lowercase();
        let mut visible = 0;
        egui::ScrollArea::vertical()
            .id_salt(("list", self.area, self.only_open, &query))
            .auto_shrink([false, false])
            .show(ui, |ui| {
                for c in &self.result.cases {
                    if self.only_open && c.status == "pass"
                        || self.area != "All areas" && self.area != c.area
                        || ![c.id, c.name, c.expected, c.evidence, c.area, c.status]
                            .iter()
                            .any(|s| s.to_lowercase().contains(&query))
                    {
                        continue;
                    }
                    visible += 1;
                    ui.separator();
                    ui.horizontal(|ui| {
                        let color = match c.status {
                            "pass" => p.accent,
                            "fail" => Color32::from_rgb(255, 117, 118),
                            "permission" | "device" => Color32::from_rgb(240, 185, 118),
                            _ => p.muted,
                        };
                        ui.add_sized(
                            [42., 24.],
                            egui::Label::new(RichText::new(c.id).monospace().color(p.muted)),
                        );
                        ui.add_sized(
                            [82., 24.],
                            egui::Label::new(RichText::new(c.area).color(p.muted)),
                        );
                        ui.vertical(|ui| {
                            ui.set_width(ui.available_width() - 215.);
                            ui.label(wiz_ui::fonts::weight(
                                ui.ctx(),
                                c.name,
                                wiz_ui::fonts::LABEL,
                            ));
                            ui.label(RichText::new(c.expected).size(13.).color(p.muted));
                            if !c.detail.is_empty() {
                                ui.label(RichText::new(&c.detail).color(color).size(12.));
                            }
                        });
                        ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                            ui.add_sized(
                                [86., 24.],
                                egui::Label::new(
                                    RichText::new(c.status.to_uppercase())
                                        .color(color)
                                        .size(12.),
                                ),
                            );
                            if let Some(ms) = c.ms {
                                ui.label(
                                    RichText::new(format!("{ms:.1} ms"))
                                        .size(12.)
                                        .color(p.muted),
                                );
                            } else {
                                ui.label(RichText::new(c.evidence).size(12.).color(p.muted));
                            }
                        });
                    });
                }
                if visible == 0 {
                    ui.label("No tests match these filters.");
                }
            });
    }
}

impl eframe::App for Lab {
    fn ui(&mut self, root: &mut Ui, _: &mut eframe::Frame) {
        let p = wiz_ui::palette(root.ctx());
        let running = self.run.is_some();
        let mut start = self.auto && !running && self.opened.elapsed().as_secs_f32() > 0.4;
        if root.input(|i| i.key_pressed(Key::Escape)) {
            root.ctx().send_viewport_cmd(ViewportCommand::Close);
        }
        wiz_ui::Header::new(Product::ExeWiz)
            .window()
            .show_inside(root, |bar| {
                bar.leading(|ui| {
                    ui.label(
                        wiz_ui::fonts::weight(ui.ctx(), "Platform tests", wiz_ui::fonts::HEADING)
                            .size(17.),
                    );
                    ui.add_space(12.);
                    ui.label(
                        RichText::new(format!(
                            "{}  /  {}  /  {}",
                            self.app.language, self.app.engine, self.result.platform
                        ))
                        .color(p.muted),
                    );
                });
                bar.trailing(|ui| {
                    start |= ui
                        .add_enabled(
                            !running,
                            Button::primary(
                                Icon::Play,
                                if running {
                                    "Running…"
                                } else {
                                    "Run all tests"
                                },
                            ),
                        )
                        .clicked();
                    if ui
                        .add_enabled(
                            !running,
                            Button::quiet(
                                Icon::View,
                                if self.pause.is_some() {
                                    "Resume"
                                } else {
                                    "Pause motion"
                                },
                            ),
                        )
                        .clicked()
                    {
                        self.pause = if self.pause.is_none() {
                            Some(self.opened.elapsed().as_secs_f32())
                        } else {
                            None
                        };
                    }
                });
            });
        if start && let Err(e) = self.start() {
            self.message = e.to_string();
        }
        egui::CentralPanel::default().frame(Frame::new().fill(p.bg).inner_margin(Margin::same(16))).show_inside(root,|ui|{
            let t=self.pause.unwrap_or_else(||self.run.as_ref().map_or(self.opened, |r|r.start).elapsed().as_secs_f32());
            let rects=self.panels(ui,t);
            if let Err(e)=self.tick(ui,rects){self.message=e.to_string();if self.auto{ui.ctx().send_viewport_cmd(ViewportCommand::Close);}}
            ui.add_space(10.);
            Frame::new().inner_margin(Margin::symmetric(12,9)).corner_radius(8).fill(p.panel).show(ui,|ui|{
                ui.set_width(ui.available_width());
                let passed=self.result.count("pass"); let failed=self.result.count("fail");
                if let Some(run)=&self.run{
                    let n=run.frames.len();
                    let recent=&run.frames[n.saturating_sub(60)..];
                    ui.horizontal(|ui|{
                        let label=if run.start.elapsed().as_secs_f64()>=LOOP_SECONDS && run.samples.len()<SAMPLE_COUNT {
                            format!("Waiting for frame samples ({}/{SAMPLE_COUNT})",run.samples.len())
                        }else{"Measuring motion and running checks".to_owned()};
                        ui.label(RichText::new(label).color(p.accent));
                        ui.label(format!("{:.1} FPS",recent.len() as f64*1000./recent.iter().sum::<f64>().max(1.)));
                        ui.add(egui::ProgressBar::new((run.start.elapsed().as_secs_f32()/LOOP_SECONDS as f32).min(1.)).desired_width(ui.available_width()));
                    });
                }else if self.result.graphics.is_some(){
                    ui.horizontal(|ui|{
                        ui.colored_label(p.accent,format!("{passed} passed"));
                        ui.colored_label(if failed>0{ui.visuals().error_fg_color}else{p.muted},format!("{failed} failed"));
                        ui.label(format!("{} outstanding",self.result.cases.len()-failed-passed));
                        ui.separator();
                        let g=self.result.graphics.as_ref().unwrap();
                        let val=|k:&str|g[k].as_f64().unwrap_or_default();
                        ui.label(format!("{:.1} FPS    Median {:.1} ms    p95 {:.1} ms    Build {:.0} ms",val("fps"),val("median_ms"),val("p95_ms"),self.app.build_ms));
                        if let Some(path)=&self.last_path{
                            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center),|ui|{
                                if ui.add(Button::quiet(Icon::Copy,"Copy report path")).on_hover_text(path.display().to_string()).clicked(){
                                    ui.ctx().copy_text(path.display().to_string());
                                }
                            });
                        }
                    });
                }else{
                    ui.label(RichText::new("Run all automated checks and measure a full six-second animation loop. Network traffic stays on this computer.").color(p.muted));
                }
                if !self.message.is_empty(){ui.colored_label(ui.visuals().error_fg_color,&self.message);}
            });
            ui.add_space(14.);
            self.checklist(ui);
        });
        if self.pause.is_none() {
            root.ctx().request_repaint();
        }
    }

    fn on_exit(&mut self, gl: Option<&eframe::glow::Context>) {
        if let (Ok(shader), Some(gl)) = (&self.shader, gl) {
            shader.destroy(gl);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn slow_renderer_gets_time_to_return_all_four_samples() {
        assert!(!sampling_complete(6.1, 150, 4));
        assert!(sampling_complete(6.2, 150, 4));
        // Observed on Apple Software Renderer. Finishing here lost three samples.
        assert!(!sampling_complete(7.691, 3, 1));
        assert!(!sampling_complete(12., 5, 3));
        assert!(sampling_complete(16., 6, 4));
        // Missing screenshots still reach the normal failure checks.
        assert!(sampling_complete(30., 5, 0));
    }

    #[test]
    fn framebuffer_fingerprint_distinguishes_channel_swaps() {
        let rect = Rect::from_min_size(egui::Pos2::ZERO, vec2(64., 48.));
        let color = |rgb| sample(&egui::ColorImage::filled([64, 48], rgb), rect, 1.);
        assert_ne!(color(Color32::RED).0, color(Color32::BLUE).0);
        assert_eq!(color(Color32::RED).1, 0);
    }
}
