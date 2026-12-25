#include <metal_stdlib>
using namespace metal;

vertex float4 orbitVertex(uint id [[vertex_id]]) {
    constexpr float2 corners[] = {float2(-1, -1), float2(3, -1), float2(-1, 3)};
    return float4(corners[id], 0, 1);
}

static float surface(float3 p, float2 spin, float radius) {
    p.yz = float2(0.8660254 * p.y - 0.5 * p.z, 0.5 * p.y + 0.8660254 * p.z);
    p.xz = float2(dot(p.xz, float2(spin.x, -spin.y)), dot(p.xz, spin.yx));
    float3 q = abs(p) - (0.735 - radius);
    return length(max(q, float3(0))) + min(max(q.x, max(q.y, q.z)), 0.0f) - radius;
}

fragment float4 orbitFragment(float4 point [[position]],
                              constant float4 &frame [[buffer(0)]],
                              constant float2 &travel [[buffer(1)]],
                              texture2d<float> image [[texture(0)]]) {
    const float2 size = frame.xy;
    const float split = floor(size.y * 0.71f);
    if (point.y >= split) {
        const float2 lane = float2(size.x, size.y - split);
        const float diameter = min(lane.y * 0.62f, lane.x * 0.19f);
        const float2 topLeft = float2(0, split) + travel * (lane - diameter);
        const float2 uv = (point.xy - topLeft) / diameter;
        float3 background = float3(0.10, 0.15, 0.24);
        if (all(uv >= 0.0f) && all(uv <= 1.0f)) {
            constexpr sampler filtering(coord::normalized, address::clamp_to_edge, filter::linear);
            float4 texel = image.sample(filtering, uv);
            background = mix(background, texel.rgb, texel.a);
        }
        return float4(background, 1);
    }

    const float2 view = float2(size.x, split);
    float2 uv = (point.xy - 0.5f * view) / min(view.x, view.y) * float2(2.7, -2.7);
    float3 sky = float3(0.057, 0.088, 0.155) + 0.028f * max(0.0f, 1.0f - length(uv));
    if (length(uv) > 1.30f) return float4(sky, 1);
    float3 p = float3(uv, 1.4);
    float2 rotation = float2(cos(frame.z + 0.6f), sin(frame.z + 0.6f));
    float radius = 0.015f + 0.72f * frame.w;
    for (int step = 0; step < 48; ++step) {
        float distance = surface(p, rotation, radius);
        if (distance < 0.0007f) {
            const float2 e = float2(0.001, 0);
            float3 n = normalize(float3(surface(p + e.xyy, rotation, radius),
                                         surface(p + e.yxy, rotation, radius),
                                         surface(p + e.yyx, rotation, radius)) - distance);
            float3 light = normalize(float3(-0.45, 0.77, 0.56));
            float glow = saturate(dot(n, light));
            float gloss = pow(saturate(dot(n, normalize(light + float3(0,0,1)))), 35.0f);
            float3 base = mix(float3(0.12,0.27,0.64), float3(0.30,0.94,0.82), glow);
            return float4(base + 0.42f * gloss, 1);
        }
        p.z -= distance;
        if (p.z < -1.35f) break;
    }
    return float4(sky, 1);
}
