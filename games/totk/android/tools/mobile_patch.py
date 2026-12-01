"""TOTK 1.4.3 handheld render-size patch, adapted from game_patches_v143.c.
Used only by the Android frame-step callback for the exact 1.4.3 build ID.
The original game's canvas factor (1280/1920) is divided out, as on iOS.
"""
import struct

BUILD_ID = '277178b7dba1b6d4949a84778d4abc58'

def emit_render_size(ctx, width=960, height=540, canvas_width=1280):
    from nso_asm import B, STP_PRE
    if canvas_width != 1280:
        raise ValueError('this bring-up profile is handheld-only')
    if not (64 <= width <= 4096 and 64 <= height <= 4096):
        raise ValueError('render dimensions must be in [64,4096]')
    # Replacing the two original integer-to-float conversions leaves both
    # original stores and the rest of the function untouched. Preserve x16/x17.
    for site, original, value in ((0x585e48, 0x1e220160, width * 1920 / canvas_width),
                                  (0x585e54, 0x1e220140, height * 1920 / canvas_width)):
        ctx.site(site, struct.pack('<I', original).hex())
        start = ctx.here()
        bits = struct.unpack('<I', struct.pack('<f', value))[0]
        for word in (STP_PRE(16, 17, 31, -16),
                     0x52800010 | ((bits & 0xffff) << 5),
                     0x72a00010 | ((bits >> 16) << 5),
                     0x1e270200,  # fmov s0,w16
                     0xa8c147f0): # ldp x16,x17,[sp],#16
            ctx.emit(word)
        ctx.emit(B(ctx.here(), site+4))
        ctx.put(site, [B(site,start)], f'MacNativeGames handheld scene {width}x{height}: preserve canvas scaling')
