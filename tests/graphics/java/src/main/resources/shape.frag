#version 330 core
in vec3 position;
out vec4 color;

void main() {
    vec3 n = normalize(cross(dFdx(position), dFdy(position)));
    if (n.z < 0.0) n = -n;
    vec3 light = normalize(vec3(-0.6, 0.9, 0.45));
    float diffuse = max(dot(n, light), 0.0);
    float highlight = pow(max(dot(n, normalize(light + vec3(0,0,1))), 0.0), 22.0);
    vec3 base = mix(vec3(0.13,0.27,0.68), vec3(0.25,0.92,0.84), diffuse);
    color = vec4(base + 0.36 * highlight, 1.0);
}
