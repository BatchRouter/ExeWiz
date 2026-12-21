#version 330 core
in vec3 vertexPosition;
in vec3 vertexNormal;
uniform vec4 layoutBox;
uniform vec2 motion;
out vec3 position;
out vec3 normal;

mat2 turn(float a) { return mat2(cos(a), sin(a), -sin(a), cos(a)); }

void main() {
    float radius = length(vertexPosition);
    vec3 sphere = vertexPosition / radius;
    position = mix(vertexPosition, sphere, motion.y);

    // Inverse transpose of the radial deformation, up to scale. The six
    // independent face normals converge to the same radial normal at the sphere.
    normal = normalize((1.0-motion.y)*vertexNormal
                       + motion.y*dot(sphere, vertexNormal)*sphere/radius);
    mat2 yaw = turn(0.65 + motion.x);
    mat2 pitch = turn(0.46);
    position.xz *= yaw;
    position.yz *= pitch;
    normal.xz *= yaw;
    normal.yz *= pitch;
    gl_Position = vec4(layoutBox.xy + position.xy*layoutBox.zw, -position.z*0.25, 1.0);
}
