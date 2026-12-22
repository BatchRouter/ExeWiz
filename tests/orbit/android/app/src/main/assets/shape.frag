#version 300 es
precision highp float;
in vec3 position;
in vec3 normal;
out vec4 color;

void main() {
    vec3 n = normalize(normal);
    vec3 light = normalize(vec3(-0.65, 0.85, 0.65));
    float specular = pow(max(dot(n, normalize(light + vec3(0,0,1))), 0.0), 28.0);
    vec3 base = mix(vec3(0.18,0.22,0.74),vec3(0.25,0.96,0.91),
                    clamp(0.5+0.32*position.y-0.18*position.x, 0.0, 1.0));
    vec3 lit = base*(0.39+0.7*max(dot(light,n),0.0)) + 0.45*specular;
    float rim = max(0.0, 1.0-abs(n.z));
    color = vec4(lit+vec3(0.19,0.24,0.38)*rim*rim, 1.0);
}
