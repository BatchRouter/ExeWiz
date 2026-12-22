#version 330 core
uniform float angle;
uniform float morph;
out vec4 color;

mat2 spin(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

float surface(vec3 p) {
    p.yz = spin(0.44) * p.yz;
    p.xz = spin(angle + 0.6) * p.xz;
    float radius = 0.025 + morph * 0.715;
    vec3 d = abs(p) - (0.74 - radius);
    return length(max(d, 0.0)) + min(max(d.x, max(d.y, d.z)), 0.0) - radius;
}

void main() {
    vec2 uv = (gl_FragCoord.xy / 448.0 - 0.5) * 2.75;
    vec3 p = vec3(uv, 2.1);
    vec3 background = vec3(0.075, 0.11, 0.18);
    color = vec4(background, 1.0);
    for (int step = 0; step < 60; ++step) {
        float d = surface(p);
        if (d < 0.0007) {
            vec2 e = vec2(0.001, 0.0);
            vec3 normal = normalize(vec3(surface(p + e.xyy), surface(p + e.yxy),
                                         surface(p + e.yyx)) - d);
            vec3 light = normalize(vec3(-0.45, 0.75, 0.55));
            float diffuse = max(dot(normal, light), 0.0);
            float spec = pow(max(dot(normal, normalize(light + vec3(0,0,1))), 0.0), 42.0);
            vec3 lit = mix(vec3(0.09,0.28,0.60), vec3(0.29,0.96,0.83), diffuse);
            color = vec4(lit + spec * 0.45 + 0.1 * (1.0-normal.z), 1.0);
            break;
        }
        p.z -= d;
        if (p.z < -1.35) break;
    }
}
