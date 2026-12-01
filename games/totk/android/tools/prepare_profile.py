#!/usr/bin/env python3
"""Create an isolated nx2android profile; never edit upstream game profiles."""
import argparse
import json
import shutil
from pathlib import Path
TITLE = '0100F2C0115B6000'

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--nx2android',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    a=p.parse_args(); dst=a.out.resolve()/TITLE
    src=a.nx2android.resolve()/'nxnative/dm/games'/TITLE
    if dst.exists():
        raise SystemExit(f'refusing to replace existing profile: {dst}')
    shutil.copytree(src,dst,ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy2(Path(__file__).with_name('mobile_patch.py'),dst/'mobile_patch.py')
    with (dst/'patches.py').open('a') as f:
        f.write('''
# MacNativeGames Android bring-up: exact-build, handheld render-size transfer.
import importlib.util as _import_util
import os as _os
from pathlib import Path as _Path
if _os.environ.get('DM_TARGET') == 'android':
    _spec = _import_util.spec_from_file_location('totk_mobile_patch', _Path(__file__).with_name('mobile_patch.py'))
    _mobile = _import_util.module_from_spec(_spec)
    _spec.loader.exec_module(_mobile)
    _original_frame_step = FRAME_STEP[_mobile.BUILD_ID]
    def _android_frame_step(ctx):
        _original_frame_step(ctx)
        _mobile.emit_render_size(ctx)
    FRAME_STEP[_mobile.BUILD_ID] = _android_frame_step
''')
    # The Android translator optimizes the ballot away in debug=False mode,
    # before its audited singleton lowering can recognize it. Preserve the
    # original shape for this exact shader, then strip unused subgroup interface
    # through SPIRV-Cross/glslc after lowering (patch_hdr_spirv.py).
    with (dst/'shader_facts_manual.tsv').open('a') as f:
        f.write('\n1eee2726aae7493e\t{"debug":true}\n')
    # Same front-end mode as the mobile MacNativeGames build. Do not also scale
    # every view: the imported patch already selects the requested scene size.
    (dst/'android.tsv').write_text('''# Snapdragon 8 Elite bring-up. Not device-validated.
status\texperimental
package\torg.macnativegames.totk.android.experimental
orientation\tlandscape
requires\tbcn
setting\toverlay=1
setting\trumble=1
setting\tdocked=0
setting\tfps=1
env\tDM_FPS_TARGET=60
env\tDM_RENDER_SCALE=1\nenv\tTOTK_HDR=1\nenv\tTOTK_MOBILE=1\nenv\tTOTK_MIP_DROP=1\nenv\tTOTK_TEX_EVICT=1\nenv\tTOTK_TEX_EVICT_MB=768
''')
    with (dst/'game.tsv').open('a') as f: f.write('\n# Mobile output canvas\nop_mode\thandheld\n')
    print(json.dumps({'profile':str(dst),'status':'experimental','hdr_game_integration':False}))

if __name__=='__main__': main()
