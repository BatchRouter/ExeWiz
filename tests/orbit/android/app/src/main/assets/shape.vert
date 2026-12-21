#version 300 es
precision highp float;
layout(location=0) in vec3 box;
layout(location=1) in vec3 faceNormal;
uniform vec2 motion;
out vec3 position;
out vec3 normal;

vec3 rotatePoint(vec3 v) {
    float a = motion.x + 0.6;
    float x = cos(a) * v.x + sin(a) * v.z;
    float z = cos(a) * v.z - sin(a) * v.x;
    return vec3(x, cos(0.44) * v.y + sin(0.44) * z, cos(0.44) * z - sin(0.44) * v.y);
}

void main() {
    vec3 sphere = normalize(box);
    position = rotatePoint(mix(box, sphere, motion.y));
    normal = rotatePoint(mix(faceNormal, sphere * dot(faceNormal, sphere) / length(box), motion.y));
    gl_Position = vec4(position.xy / 1.78, -position.z * 0.4, 1.0);
}
