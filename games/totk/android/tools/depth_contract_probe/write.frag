#version 450
layout(push_constant) uniform Params { uint id; uint negative; uint snap; uint pad; } p;
layout(location=0) out float color;
void main() {
    precise float v = float(((p.id & 15u) << 4) | (p.id >> 4)) * (1.0 / 255.0);
    gl_FragDepth = fma(v, -0.5, v) + 0.5;
    color = 0.0;
}
