in vec2 uv;
out vec4 color;
uniform vec2 viewport;
uniform float time;

mat2 rotation(float a) { return mat2(cos(a),-sin(a),sin(a),cos(a)); }

// A rounded box with constant outer extent. Its inner core vanishes at the sphere.
float surface(vec3 p, float radius) {
    vec3 q = abs(p) - vec3(0.82 - radius);
    return length(max(q,0.0)) + min(max(q.x,max(q.y,q.z)),0.0) - radius;
}

void main() {
    vec2 p = (uv * 2.0 - 1.0) * viewport / min(viewport.x, viewport.y);
    float phase = time * 1.04719755;
    float blend = smoothstep(0.075,0.925,0.5-0.5*cos(phase));
    float radius = mix(0.065,0.82,blend);
    vec3 eye = vec3(0,0,4.7);
    vec3 ray = normalize(vec3(p,-3.15));
    mat2 yaw = rotation(phase+0.69);
    mat2 pitch = rotation(-0.49+0.25*sin(phase*2.0));
    eye.yz *= pitch; eye.xz *= yaw;
    ray.yz *= pitch; ray.xz *= yaw;
    float d = 3.12;
    vec3 x;
    vec3 sky = mix(vec3(0.025,0.065,0.12),vec3(0.075,0.195,0.24),uv.y);
    vec3 rgb = sky + vec3(0.01,0.11,0.12)*exp(-1.7*dot(p,p));
    for (int i=0;i<48;i++) {
        x = eye + ray*d;
        float h = surface(x,radius);
        if(h < 0.0007 || d>6.4) break;
        d+=h;
    }
    if (d<6.4 && surface(x,radius)<0.002) {
        vec2 e = vec2(0.001,0);
        vec3 n = normalize(vec3(surface(x+e.xyy,radius)-surface(x-e.xyy,radius),
            surface(x+e.yxy,radius)-surface(x-e.yxy,radius),
            surface(x+e.yyx,radius)-surface(x-e.yyx,radius)));
        vec3 light = normalize(vec3(-0.65,0.9,0.65));
        light.yz *= pitch; light.xz *= yaw;
        float rim = pow(1.0-max(0.0,dot(n,-ray)),3.0);
        float spec = pow(max(0.0,dot(n,normalize(light-ray))),40.0);
        vec3 base = mix(vec3(0.15,0.28,0.91),vec3(0.07,0.96,0.81),smoothstep(-0.95,0.7,x.y+0.44*x.x));
        vec3 grid = abs(fract(x*4.0+0.5)-0.5) / max(fwidth(x*4.0),vec3(0.001));
        float wire = 1.0-smoothstep(0.2,1.15,min(grid.x,min(grid.y,grid.z)));
        rgb = base*(0.39+0.7*max(dot(light,n),0.0)) + vec3(0.3,0.85,1.0)*rim
            + 0.65*spec + vec3(0.12,0.34,0.38)*wire;
    }
    color = vec4(rgb,1.0);
}
