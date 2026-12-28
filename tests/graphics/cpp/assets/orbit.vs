#version 330 core
in vec3 vertexPosition;
uniform vec4 layoutBox;
uniform vec2 motion;
out vec3 position;
out vec3 direction;
mat2 turn(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }

void main() {
    vec3 n = normalize(vertexPosition);
    vec3 box = n / max(abs(n.x),max(abs(n.y),abs(n.z)));
    position = mix(box,n,motion.y);
    direction = n;
    position.xz *= turn(0.65+motion.x);
    position.yz *= turn(0.46);
    direction.xz *= turn(0.65+motion.x);
    direction.yz *= turn(0.46);
    gl_Position = vec4(layoutBox.xy+position.xy*layoutBox.zw,-position.z*0.25,1.0);
}
