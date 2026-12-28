#version 300 es
precision highp float;
in vec2 uv;
uniform sampler2D planet;
out vec4 color;
void main() {
    color = texture(planet, vec2(uv.x, 1.0 - uv.y));
}
