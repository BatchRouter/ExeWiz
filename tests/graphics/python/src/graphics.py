"""OpenGL geometry and a pygame dashboard composited onto the same framebuffer."""

import sys

import moderngl as gl
import pygame as pg

from model import ASSETS

WHITE = "#f3f6ff"
MUTED = "#a9b8d3"
MINT = "#7cf7e1"
PANEL = "#151e32"


class Renderer:
    def __init__(self):
        try:
            self.ctx = gl.create_context()
        except OSError:
            # Minimal Linux installations may only ship the versioned GLX library.
            if sys.platform != "linux" or pg.display.get_driver() != "x11":
                raise
            self.ctx = gl.create_context(libgl="libGL.so.1")
        self.name = self.ctx.info["GL_RENDERER"]
        self.shape = self.ctx.program(
            vertex_shader=(ASSETS / "shape.vert").read_text(),
            fragment_shader=(ASSETS / "shape.frag").read_text(),
        )
        self.mesh = self.ctx.vertex_array(self.shape, [])
        panel = self.ctx.program(
            vertex_shader="""#version 330
                out vec2 uv;
                void main() {
                    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
                    uv = vec2(p.x, 1.0-p.y);
                    gl_Position = vec4(2.0*p-1.0, 0, 1);
                }""",
            fragment_shader="""#version 330
                uniform sampler2D dashboard;
                in vec2 uv;
                out vec4 color;
                void main() { color = texture(dashboard, uv); }""",
        )
        self.quad = self.ctx.vertex_array(panel, [])
        self.planet = pg.image.load(ASSETS / "planet.svg").convert_alpha()
        self.fonts = {size: pg.font.Font(None, size) for size in (22, 26, 32, 46, 80)}
        self.texture = None

    def layout(self, size):
        if self.texture and self.texture.size == size:
            return
        if self.texture:
            self.texture.release()
        self.texture = self.ctx.texture(size, 4)
        self.ui = pg.Surface(size, pg.SRCALPHA)
        w, h = size
        left = round(w * 0.57)
        self.scene = pg.Rect(24, 94, left - 36, h - 220)
        self.tally = pg.Rect(left + 8, 94, w - left - 32, 184)
        self.track = pg.Rect(left + 8, 296, self.tally.w, h - 422)
        self.field = self.track.inflate(-32, -60).move(0, 12)
        self.buttons = {"run": pg.Rect(w - 202, 22, 178, 48)}
        width = (self.tally.w - 56) // 3
        for i, action in enumerate(("add", "undo", "reset")):
            self.buttons[action] = pg.Rect(self.tally.x + 20 + i * (width + 8), 210, width, 46)

    def label(self, text, x, y, size=26, color=WHITE):
        self.ui.blit(self.fonts[size].render(text, True, color), (x, y))

    def draw(self, pose, count, elapsed, timing, status, result):
        angle, morph, x, y = pose
        fps, middle, high = timing
        w, h = self.ui.get_size()
        self.ui.fill("#0a1020")
        for panel in (self.scene, self.tally, self.track):
            pg.draw.rect(self.ui, PANEL, panel, border_radius=18)
        self.label("Orbit Lab", 26, 25, 46)
        self.label("Python   /   OpenGL", 210, 35, 26, MUTED)
        self.label(f"Shape    {morph:.0%} sphere", 46, 115, 26, MINT)
        self.label(f"{elapsed:.1f} s", self.scene.right - 102, 115, 26, MUTED)
        self.label("Tally", self.tally.x + 20, 112, 26, MUTED)
        self.label(str(count), self.tally.x + 20, 140, 80)
        self.label("Image motion", self.track.x + 20, 314, 26, MUTED)
        self.ui.blit(self.planet, (self.field.x + x * (self.field.w - self.planet.get_width()),
                                   self.field.y + y * (self.field.h - self.planet.get_height())))
        captions = {"add": "Add  >", "undo": "Undo  <", "reset": "Reset  R", "run": "Run all tests"}
        for action, rect in self.buttons.items():
            active = rect.collidepoint(pg.mouse.get_pos())
            fill = "#b0fff3" if active else MINT
            if action != "run":
                fill = "#3b5376" if active else "#263651"
            pg.draw.rect(self.ui, fill, rect, border_radius=10)
            label = self.fonts[26].render(captions[action], True, "#091629" if action == "run" else WHITE)
            self.ui.blit(label, label.get_rect(center=rect.center))
        self.label(f"{fps:.1f} FPS     Median {middle:.1f} ms     p95 {high:.1f} ms", 26, h - 104)
        self.label(status, 26, h - 69, 26, MINT if result else "#ff9c92")
        software = any(s in self.name.lower() for s in ("llvmpipe", "softpipe", "swiftshader", "software"))
        mode = "Software" if software else "OpenGL"
        self.label(f"{mode}   /   {self.name}", 26, h - 34, 22, MUTED)

        self.ctx.viewport = (0, 0, w, h)
        self.ctx.clear()
        self.ctx.disable(gl.DEPTH_TEST)
        self.texture.write(pg.image.tobytes(self.ui, "RGBA"))
        self.texture.use()
        self.quad.render(vertices=3)
        side = min(self.scene.w - 8, self.scene.h - 42)
        self.ctx.viewport = (self.scene.centerx - side // 2, h - self.scene.centery - 18 - side // 2, side, side)
        self.ctx.enable(gl.DEPTH_TEST)
        self.shape["angle"] = angle
        self.shape["morph"] = morph
        self.mesh.render(vertices=6 * 6 * 36 * 36)

    def capture(self):
        h = self.ui.get_height()
        def pixels(rect):
            return self.ctx.screen.read((rect.x, h - rect.bottom, rect.w, rect.h), components=3)
        return pixels(self.scene.inflate(-24, -98)), pixels(self.field)
