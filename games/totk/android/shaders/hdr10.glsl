// Android presentation contract: input is scene-mapped linear BT.709 in
// multiples of paper white. Output is absolute-nit BT.2020 / ST.2084.
// No second tone map, and no decoding of an already-linear scene.
#ifndef TOTK_HDR10_GLSL
#define TOTK_HDR10_GLSL
vec3 totk_pq(vec3 nits) {
    vec3 y = pow(clamp(nits / 10000.0, 0.0, 1.0), vec3(2610.0 / 16384.0));
    return pow((vec3(3424.0 / 4096.0) + (2413.0 / 128.0) * y) /
               (vec3(1.0) + (2392.0 / 128.0) * y), vec3(2523.0 / 32.0));
}
vec3 totk_hdr10(vec3 linear709, float paperWhiteNits, float peakNits) {
    vec3 wide = hdr_2020(linear709) * paperWhiteNits;
    float peak = clamp(peakNits, paperWhiteNits, 10000.0);
    // Preserve luminance while contracting out-of-gamut chroma toward neutral.
    float y = clamp(dot(wide, vec3(0.262700212, 0.677998072, 0.059301717)), 0.0, peak);
    vec3 d = wide - y;
    float scale = 1.0;
    for (int i=0; i<3; ++i) {
        if (d[i] > 1e-7) scale = min(scale, (peak-y)/d[i]);
        if (d[i] < -1e-7) scale = min(scale, -y/d[i]);
    }
    return totk_pq(vec3(y) + d * max(scale, 0.0));
}
#endif
