use super::{SHADER, png_roundtrip};
use anyhow::{Result, bail};
use eframe::{
    egui::{self, Color32, Rect, TextureHandle, pos2},
    egui_glow,
    glow::{self, HasContext},
};
use std::sync::Arc;

const VERTEX: &str = r#"
out vec2 uv;
void main(){
    uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position=vec4(uv*2.0-1.0,0.0,1.0);
}
"#;

pub(super) struct Shader {
    program: glow::Program,
    array: glow::VertexArray,
    pub renderer: String,
    pub version: String,
}

impl Shader {
    pub fn new(gl: &glow::Context) -> Result<Self> {
        // SAFETY: eframe owns the current GL context for setup, painting and shutdown.
        // Shaders are fixed application resources. The vertex shader uses no buffers.
        unsafe {
            let header = if gl.version().is_embedded {
                "#version 300 es\nprecision highp float;\n"
            } else {
                "#version 150\n"
            };
            let program = gl.create_program().map_err(anyhow::Error::msg)?;
            for (kind, src) in [
                (glow::VERTEX_SHADER, VERTEX),
                (glow::FRAGMENT_SHADER, SHADER),
            ] {
                let shader = gl.create_shader(kind).map_err(anyhow::Error::msg)?;
                gl.shader_source(shader, &format!("{header}{src}"));
                gl.compile_shader(shader);
                if !gl.get_shader_compile_status(shader) {
                    let log = gl.get_shader_info_log(shader);
                    gl.delete_shader(shader);
                    gl.delete_program(program);
                    bail!("{log}");
                }
                gl.attach_shader(program, shader);
                gl.delete_shader(shader);
            }
            gl.link_program(program);
            if !gl.get_program_link_status(program) {
                let log = gl.get_program_info_log(program);
                gl.delete_program(program);
                bail!("{log}");
            }
            let array = gl.create_vertex_array().map_err(anyhow::Error::msg)?;
            Ok(Self {
                program,
                array,
                renderer: gl.get_parameter_string(glow::RENDERER),
                version: gl.get_parameter_string(glow::VERSION),
            })
        }
    }

    pub fn draw(&self, ui: &egui::Ui, rect: Rect, time: f32) {
        let (program, array) = (self.program, self.array);
        let cb = egui_glow::CallbackFn::new(move |info, painter| {
            let gl = painter.gl();
            let size = info.viewport_in_pixels();
            // SAFETY: this callback runs on the same live GL context as new().
            // egui sets the viewport and restores its pipeline after the callback.
            unsafe {
                gl.use_program(Some(program));
                gl.bind_vertex_array(Some(array));
                gl.uniform_1_f32(gl.get_uniform_location(program, "time").as_ref(), time);
                gl.uniform_2_f32(
                    gl.get_uniform_location(program, "viewport").as_ref(),
                    size.width_px as f32,
                    size.height_px as f32,
                );
                gl.draw_arrays(glow::TRIANGLES, 0, 3);
                gl.bind_vertex_array(None);
                gl.use_program(None);
            }
        });
        ui.painter().add(egui::PaintCallback {
            rect,
            callback: Arc::new(cb),
        });
    }

    pub fn destroy(&self, gl: &glow::Context) {
        // SAFETY: called once by on_exit, after the last paint.
        unsafe {
            gl.delete_vertex_array(self.array);
            gl.delete_program(self.program);
        }
    }
}

pub(super) struct Scene(Vec<TextureHandle>);

impl Scene {
    pub fn new(ctx: &egui::Context) -> Result<Self> {
        let mut layers = Vec::new();
        // Periodic silhouettes keep both ends of each moving PNG seamless.
        for layer in 0..4 {
            let mut pixels = vec![];
            for y in 0..200 {
                for x in 0..400 {
                    let u = x as f32 / 400.;
                    let v = y as f32 / 200.;
                    let phase = u * std::f32::consts::TAU;
                    let sky = |a: f32, b: f32| (a + (b - a) * v.min(0.7) / 0.7) as u8;
                    let ridge =
                        |k: f32| ((phase * k).sin().asin() * std::f32::consts::FRAC_2_PI).abs();
                    let mut pixel = [0, 0, 0, 0];
                    match layer {
                        0 => {
                            pixel = [sky(36., 255.), sky(34., 145.), sky(99., 103.), 255];
                            if (x - 258) * (x - 258) + (y - 82) * (y - 82) < 37 * 37 {
                                pixel = [255, 225, 164, 255];
                            }
                            if y < 66 && (x * 1477 + y * 6151 + x * y) % 879 == 1 {
                                pixel = [255, 236, 215, 255];
                            }
                        }
                        1 => {
                            let h = 0.36 + 0.18 * ridge(2.) + 0.09 * ridge(5.) + 0.04 * ridge(13.);
                            if v > h {
                                pixel = if v < h + 0.038 && h < 0.515 {
                                    [255, 192, 166, 255]
                                } else {
                                    [157, 87, 135, 255]
                                };
                            }
                        }
                        2 => {
                            if v > 0.60
                                + 0.095 * (phase * 2.).cos()
                                + 0.04 * ridge(5.)
                                + 0.027 * ridge(11.)
                            {
                                pixel = [79, 57, 120, 255];
                            }
                        }
                        _ => {
                            let base = 0.835 + 0.041 * phase.sin() + 0.037 * (phase * 3.).sin();
                            let tree = 0.08 + 0.13 * ((x / 16 * 37) % 13) as f32 / 13.;
                            let dx = ((x % 16) as f32 - 8.).abs() / 8.;
                            if v > base || (v > base - tree && dx < (v - base + tree) / tree * 0.88)
                            {
                                pixel = [22, 31, 69, 255];
                            }
                        }
                    }
                    pixels.extend_from_slice(&pixel);
                }
            }
            let decoded = png_roundtrip(400, 200, &pixels)?;
            layers.push(ctx.load_texture(
                format!("ridge-{layer}"),
                egui::ColorImage::from_rgba_unmultiplied([400, 200], &decoded),
                egui::TextureOptions::LINEAR,
            ));
        }
        Ok(Self(layers))
    }

    pub fn draw(&self, ui: &egui::Ui, rect: Rect, t: f32) {
        let painter = ui.painter().with_clip_rect(rect.intersect(ui.clip_rect()));
        for (layer, texture) in self.0.iter().enumerate() {
            let speed = [0., 0.028, 0.061, 0.117][layer];
            let shift = (t * speed) % 1.;
            for copy in 0..=1 {
                let r = rect.translate(egui::vec2((copy as f32 - shift) * rect.width(), 0.));
                painter.image(
                    texture.id(),
                    r,
                    Rect::from_min_max(pos2(0., 0.), pos2(1., 1.)),
                    Color32::WHITE,
                );
            }
        }
        for i in 0..4 {
            let x = rect.left() + rect.width() * (0.12 + 0.075 * i as f32 + t * 0.046).fract();
            let y = rect.top()
                + rect.height() * (0.24 + 0.036 * (t + i as f32).sin() + 0.027 * i as f32);
            let d = 3. * (t * 4. + i as f32).cos();
            painter.line(
                vec![pos2(x - 5., y - d), pos2(x, y), pos2(x + 5., y - d)],
                egui::Stroke::new(1.7_f32, Color32::from_rgb(39, 31, 68)),
            );
        }
    }
}
