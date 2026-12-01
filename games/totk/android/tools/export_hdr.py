#!/usr/bin/env python3
"""Translate the PR's scene math to GLSL; fail closed if its MSL shape changes.
This exports math only, not the game's compose/post hooks or FP16 shadow targets.
"""
import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'third_party/d2r_gfx/gfx/nvn/totk_hdr_compose.h'

def export(source):
    begin = source.index('static NSString *totk_hdr_scene_msl(void) {')
    end = source.index('\nstatic NSString *totk_hdr_uniform(', begin)
    parts = re.findall(r'@?("(?:\\.|[^"\\])*")', source[begin:end])
    text = ''.join(ast.literal_eval(p) for p in parts)
    required = ('hdr_scene_map', 'hdr_mb_donor', 'hdr_extended', 'hdr_2020', 'hdr_709')
    if not all(name in text for name in required):
        raise ValueError('scene math layout changed')
    # Metal vector relational operators produce boolean vectors; GLSL requires
    # named relational builtins. mix(x,y,bvec) has Metal select semantics.
    replacements = {
        '!isfinite(raw)': 'bvec3(isnan(raw.x)||isinf(raw.x),isnan(raw.y)||isinf(raw.y),isnan(raw.z)||isinf(raw.z))',
        'wide>p': 'greaterThan(wide,vec3(p))',
        'select(': 'mix(', 'rsqrt(': 'inversesqrt(',
    }
    for a, b in replacements.items(): text = text.replace(a, b)
    for n in (2, 3, 4): text = text.replace(f'float{n}', f'vec{n}')
    if any(t in text for t in ('select(', 'isfinite(', 'float3', 'wide>p')):
        raise ValueError('untranslated Metal expression')
    return ('// Generated from MacNativeGames totk_hdr_compose.h.\n'
            '// RenoDX-derived scene math; see ../third_party/d2r_gfx/gfx/nvn/LICENSE.renodx.\n'
            '#ifndef TOTK_SCENE_GLSL\n#define TOTK_SCENE_GLSL\n' + text + '\n#endif\n')

def main():
    p = argparse.ArgumentParser(); p.add_argument('--out', required=True, type=Path)
    a = p.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    raw = SOURCE.read_bytes()
    result = export(raw.decode())
    (a.out / 'totk_scene.glsl').write_text(result)
    (a.out / 'hdr-source.json').write_text(json.dumps({
        'source': str(SOURCE.relative_to(ROOT)), 'source_sha256': hashlib.sha256(raw).hexdigest(),
        'glsl_sha256': hashlib.sha256(result.encode()).hexdigest(),
        'game_integration': False,
    }, indent=2) + '\n')

if __name__ == '__main__': main()
