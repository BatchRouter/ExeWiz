#version 330 core
in vec3 vertexPosition;
uniform mat4 mvp;
uniform float angle;
uniform float fraction;
out vec3 world;

void main() {
    vec3 n = normalize(vertexPosition);
    float face = max(abs(n.x), max(abs(n.y), abs(n.z)));
    vec3 cube = n * (0.8 / face);
    vec3 point = mix(cube, n * 0.98, fraction);
    float a = angle + 0.56;
    point.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * point.xz;
    world = point;
    gl_Position = mvp * vec4(point, 1);
}
