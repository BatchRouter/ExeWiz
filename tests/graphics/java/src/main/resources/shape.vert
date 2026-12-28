#version 330 core
uniform float angle;
uniform float morph;
uniform vec2 scale;
out vec3 position;
const ivec2 offset[6] = ivec2[6](ivec2(0,0), ivec2(1,0), ivec2(1,1),
                                  ivec2(0,0), ivec2(1,1), ivec2(0,1));
mat2 rotation(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

void main() {
    // Each face is a 48 by 48 grid. Project the vertices onto a sphere as it rounds.
    int cell = gl_VertexID / 6;
    int face = cell / (48 * 48);
    vec2 grid = vec2(ivec2(cell % 48, cell / 48 % 48) + offset[gl_VertexID % 6]) / 24.0 - 1.0;
    vec3 v = vec3(grid, face % 2 == 0 ? 1.0 : -1.0);
    if (face / 2 == 1) v = v.yzx;
    if (face / 2 == 2) v = v.zxy;
    position = mix(v, normalize(v) * 1.16, morph);
    position.xz = rotation(angle + 0.6) * position.xz;
    position.yz = rotation(-0.45) * position.yz;
    gl_Position = vec4(position.xy * scale, -position.z, 1.95 - position.z * 0.12);
}
