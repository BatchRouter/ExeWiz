#version 330
uniform float angle;
uniform float morph;
out vec3 position;
const int grid = 36;
const vec2 corners[6] = vec2[](vec2(0,0), vec2(1,0), vec2(1,1),
                               vec2(0,0), vec2(1,1), vec2(0,1));
mat2 rotate(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

void main() {
    // Generate a grid on each face without duplicating mesh data on the CPU.
    int cell = gl_VertexID / 6;
    int face = cell / (grid * grid);
    vec2 uv = (vec2(cell % grid, (cell / grid) % grid) + corners[gl_VertexID % 6])
              * (2.0 / float(grid)) - 1.0;
    float side = face % 2 == 0 ? 1.0 : -1.0;
    vec3 cube = face < 2 ? vec3(side, uv) :
                face < 4 ? vec3(uv.x, side, uv.y) : vec3(uv, side);
    position = mix(cube, normalize(cube) * 1.25, morph);
    position.xz = rotate(angle + 0.62) * position.xz;
    position.yz = rotate(0.5) * position.yz;
    gl_Position = vec4(position.xy * 0.53, -position.z * 0.25, 1.0);
}
