#version 330 core
in vec3 position;
in vec3 direction;
uniform vec2 motion;
uniform vec3 highlight;
out vec4 finalColor;
void main() {
    vec3 n = normalize(mix(normalize(cross(dFdx(position),dFdy(position))),direction,motion.y));
    vec3 key = normalize(vec3(-0.7,1.0,0.6));
    float specular = pow(max(dot(n,normalize(vec3(0,0,1)+key)),0.0),24.0);
    vec3 pigment = mix(vec3(0.28,0.17,0.65),highlight,0.52+position.y*0.35);
    vec3 rim = vec3(0.21,0.25,0.31)*pow(1.0-abs(n.z),2.0);
    finalColor = vec4(pigment*(0.5+0.65*max(dot(n,key),0.0))+rim+specular*0.3,1.0);
}
