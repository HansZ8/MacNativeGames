#version 450
layout(push_constant) uniform Params { uint id; uint negative; uint snap; uint pad; } p;
void main() {
    vec2 pos = vec2((gl_VertexIndex << 1) & 2, gl_VertexIndex & 2);
    precise float v = float(((p.id & 15u) << 4) | (p.id >> 4)) * (1.0 / 255.0);
    precise float d = fma(v, -0.5, v) + 0.5;
    if (p.snap != 0u) d = (floor(d * 65535.0 + 0.5) + 0.125) / 65535.0;
    precise float z = p.negative != 0u ? (d - 0.5) * 2.0 : d;
    gl_Position = vec4(pos * 2.0 - 1.0, z, 1.0);
}
