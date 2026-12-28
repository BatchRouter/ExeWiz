varying vec3 lightNormal;
varying vec3 worldPos;

#ifdef VERTEX
attribute vec3 FaceNormal;
uniform float angle;
uniform float morph;

vec3 turn(vec3 point) {
    float a = angle + 0.62;
    point.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * point.xz;
    float tilt = -0.5;
    point.yz = mat2(cos(tilt), sin(tilt), -sin(tilt), cos(tilt)) * point.yz;
    return point;
}

vec4 position(mat4 transform_projection, vec4 vertex) {
    vec3 radial = normalize(vertex.xyz);
    worldPos = turn(mix(vertex.xyz, 1.24 * radial, morph));
    lightNormal = turn(mix(FaceNormal, radial, morph));
    vec4 clip = transform_projection * vec4(worldPos.xy, 0.0, 1.0);
    clip.z = -worldPos.z * 0.4;
    return clip;
}
#endif

#ifdef PIXEL
vec4 effect(vec4 tint, Image tex, vec2 uv, vec2 screen) {
    vec3 normal = normalize(lightNormal);
    vec3 light = normalize(vec3(-0.4, -0.8, 0.5));
    float brightness = max(0.0, dot(normal, light));
    float gloss = pow(max(0.0, dot(normal, normalize(light + vec3(0,0,1)))), 28.0);
    vec3 cyan = vec3(0.10, 0.91, 0.88);
    vec3 violet = vec3(0.48, 0.28, 0.98);
    vec3 surface = mix(cyan, violet, smoothstep(-1.6, 1.6, worldPos.y + worldPos.x * 0.3));
    return vec4(surface * (0.55 + 0.54 * brightness) + 0.4 * gloss, 1.0);
}
#endif
