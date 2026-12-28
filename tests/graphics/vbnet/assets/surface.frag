#version 330 core
in vec3 world;
out vec4 color;

void main() {
    vec3 normal = normalize(cross(dFdx(world), dFdy(world)));
    vec3 light = normalize(vec3(-0.45,0.8,0.55));
    float brightness = max(0.0, dot(normal, light));
    vec3 lit = mix(vec3(0.58,0.16,0.18), vec3(1.0,0.75,0.37), brightness);
    color = vec4(lit, 1.0);
}
