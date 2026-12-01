#!/usr/bin/env python3
"""Patch only authenticated TOTK 1.4.3 compose/post SPIR-V shaders.
The game's disabled SDR branch remains intact; the host supplies HDR uniforms
only while rendering into a current-frame FP16 companion.
"""
import argparse
import hashlib
import re
import subprocess
from pathlib import Path
from export_hdr import export, SOURCE

COUNTER='1eee2726aae7493e'
KEYS={
 COUNTER:'1eee2726aae7493ec0506b96a54c89cb18bf6bd98f64c29641aa8e67ed642326',
 '0ac9a54938974396':'0ac9a54938974396134d911dc0f29c79ce43e3d8cd50b11ee8b85a48ead6d2a5',
 'ac58fc18eda5f387':'ac58fc18eda5f3878b16074dc28cd441644a66710f1b73954d39e57ac357561b',
}
CONFIG='''layout(set=0,binding=250,std140) uniform TotkHDR {
    vec4 display; vec4 tone; vec4 color; vec4 art;
} totk_hdr_config;
'''

def patch_glsl(key,source):
    if key not in KEYS: raise ValueError('shader outside the audited pair')
    if re.search(r'binding\s*=\s*250\b',source): raise ValueError('HDR binding collision')
    # Preserve reflection names consumed by the native binding decoder.
    for kind,block,body,instance in re.findall(r'(uniform|buffer) (\w+)\s*\{([^}]+)\}\s*(\w+);',source):
        source=source.replace(kind+' '+block+'\n',kind+' Block_'+block+'\n',1)
        source=re.sub(r'\b'+re.escape(instance)+r'\b',block,source)
    if key==COUNTER:
        if 'subgroup' in source.lower() or 'atomicAdd' not in source or 'gl_InstanceIndex' not in source:
            raise ValueError('singleton visibility-counter layout changed')
        return source
    if key=='0ac9a54938974396':
        anchors=['fp_c1._m0[0].z','fp_c3._m0[0].y','    _34.w = 0.0;']
        if any(x not in source for x in anchors): raise ValueError('compose translator layout changed')
        for result,ch in [('_51','x'),('_53','y'),('_55','z')]:
            expr=f'min(_47.{ch}, 10000.0) + _49.{ch}'
            direct=f'float {result} = {expr};'
            precise=r'precise float (_\d+) = '+re.escape(expr)+r';\s+float '+result+r' = \1;'
            if direct not in source and not re.search(precise,source):
                raise ValueError('compose translator layout changed: '+ch)
        body='''    if(totk_hdr_config.display.x>0.5) {
        _34.xyz=hdr_scene_map(min(_47,vec3(10000.0))*totk_hdr_config.color.y+_49,
            vec3(0.2989000082,fp_c1._m0[0].x,fp_c1._m0[0].y),fp_c1._m0[0].z,fp_c3._m0[0].xy,
            totk_hdr_config.display.y,totk_hdr_config.tone,totk_hdr_config.color,totk_hdr_config.art)*totk_hdr_config.display.z;
    }
'''
        source=source.replace('    _34.w = 0.0;',body+'    _34.w = 0.0;',1)
        source=source.replace('void main()',export(SOURCE.read_text())+'\nvoid main()',1)
    else:
        # Only the three final RGB clamps are removed. Edge/weight clamps and
        # the game's reciprocal 1/3.5 and 3.5 gains remain unchanged.
        for ch in 'xyz':
            pattern=r'    _32\.'+ch+r' = clamp\((.+), 0\.0, 1\.0\) \* 3\.5;'
            hits=list(re.finditer(pattern,source))
            if len(hits)==1:
                expr=hits[0].group(1)
                repl=f'    float hdrPost_{ch} = {expr};\n    _32.{ch} = (totk_hdr_config.display.x>0.5 ? hdrPost_{ch} : clamp(hdrPost_{ch},0.0,1.0))*3.5;'
            else:
                pattern=r'    precise float (_\d+) = clamp\((.+), 0\.0, 1\.0\) \* 3\.5;\s+_32\.'+ch+r' = \1;'
                hits=list(re.finditer(pattern,source))
                if len(hits)!=1: raise ValueError('post translator output layout changed: '+ch)
                temp,expr=hits[0].groups()
                repl=f'    precise float hdrPost_{ch} = {expr};\n    precise float {temp} = (totk_hdr_config.display.x>0.5 ? hdrPost_{ch} : clamp(hdrPost_{ch},0.0,1.0))*3.5;\n    _32.{ch} = {temp};'
            source=source[:hits[0].start()]+repl+source[hits[0].end():]
    return source.replace('void main()',CONFIG+'\nvoid main()',1)

def main():
    p=argparse.ArgumentParser();p.add_argument('key');p.add_argument('input',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--cross',required=True);p.add_argument('--glslc',required=True);p.add_argument('--source-sha256',required=True)
    a=p.parse_args()
    if KEYS.get(a.key)!=a.source_sha256: raise ValueError('original shader full SHA256 mismatch')
    glsl=subprocess.check_output([a.cross,str(a.input),'--vulkan-semantics'],text=True)
    modified=patch_glsl(a.key,glsl);src=a.output.with_suffix('.singleton.vert' if a.key==COUNTER else '.hdr.frag');src.write_text(modified)
    # Keep OpName records: descriptor reflection depends on those names.
    subprocess.run([a.glslc,'--target-env=vulkan1.1','-O0',str(src),'-o',str(a.output)],check=True)
    print(f'HDR {a.key}: {hashlib.sha256(a.output.read_bytes()).hexdigest()}')

if __name__=='__main__': main()
