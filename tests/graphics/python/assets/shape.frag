#version 330
in vec3 position;
out vec4 color;
void main() {
    vec3 n = normalize(cross(dFdx(position), dFdy(position)));
    vec3 light = normalize(vec3(-0.55, 0.85, 0.65));
    float diffuse = max(dot(n, light), 0.0);
    float specular = pow(max(dot(n, normalize(light + vec3(0,0,1))), 0.0), 30.0);
    vec3 base = mix(vec3(0.40,0.22,0.96), vec3(0.07,0.94,0.87),
                    smoothstep(-1.5, 1.6, position.y - position.x * 0.45));
    color = vec4(base * (0.53 + 0.55 * diffuse) + 0.48 * specular, 1);
}
