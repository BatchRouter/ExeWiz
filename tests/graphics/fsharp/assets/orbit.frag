#version 330 core
uniform vec2 phase;
out vec4 outputColor;

float distanceToSurface(vec3 v) {
    float a = phase.x + 0.65;
    v.yz = mat2(0.866, 0.5, -0.5, 0.866) * v.yz;
    v.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * v.xz;
    v = abs(v);
    float box = max(v.x, max(v.y, v.z)) - 0.70;
    return mix(box, length(v) - 0.86, phase.y);
}

void main() {
    vec2 screen = gl_FragCoord.xy / 192.0 - 1.0;
    vec3 eye = vec3(0,0,3.8);
    vec3 ray = normalize(vec3(screen, -2.94));
    outputColor = vec4(0.086, 0.106, 0.176, 1.0);
    for (int i = 0; i < 48; i++) {
        float stepSize = distanceToSurface(eye);
        if (stepSize < 0.001) {
            vec2 e = vec2(0.002, 0);
            vec3 normal = normalize(vec3(
                distanceToSurface(eye + e.xyy) - distanceToSurface(eye - e.xyy),
                distanceToSurface(eye + e.yxy) - distanceToSurface(eye - e.yxy),
                distanceToSurface(eye + e.yyx) - distanceToSurface(eye - e.yyx)));
            float brightness = clamp(dot(normal, normalize(vec3(-0.2,0.9,0.55))), 0.0, 1.0);
            vec3 tint = mix(vec3(0.23,0.16,0.63),vec3(0.46,0.85,1.0),brightness);
            float rim = pow(1.0 - clamp(dot(normal, -ray), 0.0, 1.0), 3.0);
            outputColor = vec4(tint + rim * vec3(0.7,0.6,0.2), 1.0);
            return;
        }
        eye += stepSize * ray;
        if (eye.z < -1.3) break;
    }
}
