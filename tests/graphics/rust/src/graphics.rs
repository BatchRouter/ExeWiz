use crate::model::Motion;
use eframe::{
    egui, egui_glow,
    glow::{self, HasContext},
};
use std::sync::Arc;

pub struct Scene {
    program: glow::Program,
    array: glow::VertexArray,
    pub renderer: String,
    pub planet: egui::TextureHandle,
}

fn decode() -> Result<egui::ColorImage, String> {
    let image = image::load_from_memory(include_bytes!("../assets/planet.png"))
        .map_err(|e| e.to_string())?
        .to_rgba8();
    if image.dimensions() != (64, 64) {
        return Err("Expected a 64 by 64 planet".into());
    }
    Ok(egui::ColorImage::from_rgba_unmultiplied(
        [64, 64],
        image.as_raw(),
    ))
}

impl Scene {
    pub fn new(cc: &eframe::CreationContext<'_>) -> Result<Self, String> {
        let planet = cc
            .egui_ctx
            .load_texture("planet", decode()?, Default::default());
        let gl = cc.gl.as_deref().ok_or("OpenGL is unavailable")?;
        // SAFETY: the creation callback owns the current context. Only compiled shaders are linked.
        unsafe {
            let program = gl.create_program()?;
            for (kind, source) in [
                (glow::VERTEX_SHADER, include_str!("../assets/orbit.vs")),
                (glow::FRAGMENT_SHADER, include_str!("../assets/orbit.fs")),
            ] {
                let shader = gl.create_shader(kind)?;
                gl.shader_source(shader, source);
                gl.compile_shader(shader);
                if !gl.get_shader_compile_status(shader) {
                    let failure = gl.get_shader_info_log(shader);
                    gl.delete_shader(shader);
                    gl.delete_program(program);
                    return Err(failure);
                }
                gl.attach_shader(program, shader);
                gl.delete_shader(shader);
            }
            gl.link_program(program);
            if !gl.get_program_link_status(program) {
                let failure = gl.get_program_info_log(program);
                gl.delete_program(program);
                return Err(failure);
            }
            let mut renderer = gl.get_parameter_string(glow::RENDERER);
            if ["llvmpipe", "softpipe", "SwiftShader"]
                .iter()
                .any(|name| renderer.contains(name))
            {
                renderer.push_str(" (software)");
            }
            let array = gl.create_vertex_array()?;
            Ok(Self {
                program,
                array,
                renderer,
                planet,
            })
        }
    }

    pub fn draw(&self, ui: &egui::Ui, rect: egui::Rect, track: egui::Rect, pose: Motion) {
        let (program, array) = (self.program, self.array);
        let cb = egui_glow::CallbackFn::new(move |info, painter| {
            let gl = painter.gl();
            let bounds = info.viewport_in_pixels();
            let (w, h) = (bounds.width_px as f32, bounds.height_px as f32);
            // SAFETY: eframe calls this on its render thread with the same live GL context.
            unsafe {
                gl.use_program(Some(program));
                gl.bind_vertex_array(Some(array));
                gl.uniform_3_f32(
                    gl.get_uniform_location(program, "viewport").as_ref(),
                    bounds.left_px as f32 + w / 2.,
                    bounds.from_bottom_px as f32 + h / 2.,
                    w.min(h) * 0.27,
                );
                gl.uniform_2_f32(
                    gl.get_uniform_location(program, "motion").as_ref(),
                    pose.angle,
                    pose.morph,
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
        let size = egui::Vec2::splat(64.);
        let corner = track.min + (track.size() - size) * egui::vec2(pose.x, pose.y);
        ui.painter().image(
            self.planet.id(),
            egui::Rect::from_min_size(corner, size),
            egui::Rect::from_min_max(egui::Pos2::ZERO, egui::pos2(1., 1.)),
            egui::Color32::WHITE,
        );
    }

    pub fn destroy(&self, gl: &glow::Context) {
        // SAFETY: called once by the owning window before the context is released.
        unsafe {
            gl.delete_vertex_array(self.array);
            gl.delete_program(self.program);
        }
    }
}

#[test]
fn planet_decodes() {
    assert_eq!(decode().unwrap().size, [64, 64]);
}
