#version 330 core
uniform vec3 viewport;
uniform vec2 motion;
out vec4 finalColor;

mat2 turn(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

// A rounded box with a shrinking core turns into a sphere.
float surface(vec3 p) {
    p.yz *= turn(0.42);
    p.xz *= turn(motion.x + 0.56);
    float radius = mix(0.035, 1.0, motion.y);
    vec3 q = abs(p) - (1.0 - radius);
    return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0) - radius;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - viewport.xy) / viewport.z;
    vec3 p = vec3(uv, 2.0);
    for (int i = 0; i < 48; ++i) {
        float stepSize = surface(p);
        if (stepSize < 0.001) break;
        p.z -= stepSize;
        if (p.z < -2.0) discard;
    }
    if (surface(p) > 0.002) discard;
    vec2 d = vec2(0.002, 0.0);
    vec3 n = normalize(vec3(surface(p+d.xyy)-surface(p-d.xyy),
                            surface(p+d.yxy)-surface(p-d.yxy),
                            surface(p+d.yyx)-surface(p-d.yyx)));
    vec3 light = normalize(vec3(-0.65, 0.85, 0.65));
    float specular = pow(max(dot(n, normalize(light + vec3(0,0,1))), 0.0), 28.0);
    vec3 base = mix(vec3(0.35,0.19,0.67),vec3(0.98,0.66,0.34),0.5+0.32*p.y-0.18*p.x);
    vec3 color = base*(0.39+0.7*max(dot(light,n),0.0)) + 0.45*specular;
    finalColor = vec4(color+vec3(0.19,0.24,0.38)*pow(1.0-abs(n.z),2.0),1.0);
}
