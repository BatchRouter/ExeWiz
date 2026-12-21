#version 300 es
precision highp float;
in vec2 uv;
uniform vec2 motion;
out vec4 color;
mat2 turn(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

float distanceToShape(vec3 p) {
    p.yz *= turn(0.44);
    p.xz *= turn(0.6 + motion.x);
    float radius = mix(0.025, 1.0, motion.y);
    vec3 q = abs(p) - (1.0 - radius);
    return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - radius;
}

void main() {
    vec3 p = vec3((uv - 0.5) * 3.5, 2.0);
    for (int i = 0; i < 40; ++i) {
        float stepSize = distanceToShape(p);
        if (stepSize < 0.001) break;
        p.z -= stepSize;
        if (p.z < -2.0) discard;
    }
    if (distanceToShape(p) > 0.002) discard;
    vec2 d = vec2(0.003, 0.0);
    vec3 n = normalize(vec3(distanceToShape(p+d.xyy)-distanceToShape(p-d.xyy),
                            distanceToShape(p+d.yxy)-distanceToShape(p-d.yxy),
                            distanceToShape(p+d.yyx)-distanceToShape(p-d.yyx)));
    vec3 light = normalize(vec3(-0.65, 0.85, 0.65));
    float specular = pow(max(dot(n, normalize(light + vec3(0,0,1))), 0.0), 28.0);
    vec3 base = mix(vec3(0.18,0.22,0.74),vec3(0.25,0.96,0.91),0.5+0.32*p.y-0.18*p.x);
    vec3 lit = base*(0.39+0.7*max(dot(light,n),0.0)) + 0.45*specular;
    color = vec4(lit+vec3(0.19,0.24,0.38)*pow(1.0-abs(n.z),2.0),1.0);
}
