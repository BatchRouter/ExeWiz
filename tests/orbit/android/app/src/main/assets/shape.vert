#version 300 es
precision highp float;
precision highp int;
uniform vec2 motion;
out vec3 position;
out vec3 normal;
mat2 turn(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

void main() {
    // All six cube faces share identical edge coordinates at every morph value.
    const ivec2 offset[6] = ivec2[6](ivec2(0,0), ivec2(1,0), ivec2(1,1),
                                       ivec2(0,0), ivec2(1,1), ivec2(0,1));
    int cell = gl_VertexID / 6;
    int face = cell / 1024;
    ivec2 index = ivec2(cell % 32, (cell / 32) % 32) + offset[gl_VertexID % 6];
    vec2 grid = vec2(index) / 16.0 - 1.0;
    vec3 axis = face < 2 ? vec3(1,0,0) : (face < 4 ? vec3(0,1,0) : vec3(0,0,1));
    vec3 faceNormal = axis * (face % 2 == 0 ? 1.0 : -1.0);
    vec3 box = faceNormal + grid.x * axis.zxy + grid.y * axis.yzx;
    vec3 sphere = normalize(box);
    position = mix(box, sphere, motion.y);
    normal = mix(faceNormal, sphere, motion.y);
    mat2 yaw = turn(0.6 + motion.x);
    mat2 tilt = turn(0.44);
    position.xz *= yaw;
    position.yz *= tilt;
    normal.xz *= yaw;
    normal.yz *= tilt;
    gl_Position = vec4(position.xy / 1.78, -position.z * 0.4, 1.0);
}
