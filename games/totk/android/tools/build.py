#!/usr/bin/env python3
"""Build the integrated TOTK Android runtime and HDR diagnostics.
No game data is packed, and this command never installs on a device.
"""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys

ANDROID=Path(__file__).resolve().parents[1]
TITLE='0100F2C0115B6000'
PIN='e490097eb247b1bb6a2d9952f754cd0f070c86e6'

def run(args, env=None):
    print('Running:', ' '.join(map(str,args)),flush=True)
    subprocess.run(list(map(str,args)),check=True,env=env)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--nx2android',type=Path,required=True)
    p.add_argument('--ndk',type=Path,required=True)
    p.add_argument('--profiles',type=Path,required=True,help='output of prepare_profile.py')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); nx=a.nx2android.resolve(); ndk=a.ndk.resolve(); out=a.out.resolve()
    profiles=a.profiles.resolve(); out.mkdir(parents=True,exist_ok=True)
    rev=subprocess.check_output(['git','-C',str(nx),'rev-parse','HEAD'],text=True).strip()
    if rev!=PIN: raise SystemExit(f'unreviewed nx2android revision: {rev}; expected {PIN}')
    lock=json.loads((ANDROID/'patches/backend-source-lock.json').read_text())
    for name,want in lock['files'].items():
        path=nx/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=want:
            raise SystemExit('backend source differs from the recorded port: '+name)
    patcher=(nx/'nxnative/dm/tools/patch_nso.py').read_text()
    if "os.environ.get('DM_GAMES_FIRST') == '1'" not in patcher:
        raise SystemExit('apply android/patches/nx2android-external-profiles.patch first')
    if not (profiles/TITLE/'mobile_patch.py').is_file(): raise SystemExit('prepare the mobile profile first')
    host='darwin-x86_64' if sys.platform=='darwin' else 'linux-x86_64'
    cc=ndk/f'toolchains/llvm/prebuilt/{host}/bin/aarch64-linux-android31-clang'
    glslc=ndk/f'shader-tools/{host}/glslc'
    if not cc.is_file() or not glslc.is_file(): raise SystemExit('NDK compiler / glslc missing')
    hdr=out/'hdr'
    run([sys.executable,ANDROID/'tools/export_hdr.py','--out',hdr])
    shutil.copy2(ANDROID.parent/'third_party/d2r_gfx/gfx/nvn/LICENSE.renodx',hdr/'LICENSE.renodx')
    run([glslc,'--target-env=vulkan1.1',f'-I{hdr}',f'-I{ANDROID / "shaders"}',ANDROID/'shaders/hdr_probe.comp','-o',hdr/'hdr_probe.spv'])
    run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror','-Wl,-z,max-page-size=16384',ANDROID/'hdr_probe.c','-lvulkan','-lm','-o',hdr/'totk-hdr-probe'])
    env=dict(os.environ,DM_TARGET='android',DM_GAME=TITLE,DM_GAMES_FIRST='1',DM_GAMES_DIR=str(profiles))
    run([sys.executable,nx/'nxnative/dm/android/build.py','--game',TITLE,'--ndk',ndk,'--out',out/'host','--lib','--release','--jobs','6'],env)
    apk=out/'TOTK-Android-experimental-host.apk'
    run([sys.executable,nx/'nxnative/dm/android/apk/mkapk.py',out/'host/libdmhost.so',apk,out/'private-signing.json',
         '--package','org.macnativegames.totk.android.experimental','--label','Tears of the Kingdom','--lib','dmhost','--landscape','--release','--min-sdk','31'])
    manifest={
        'status':'integrated-runtime-built; use package.py to assemble game data', 'target':'Snapdragon 8 Elite / Adreno 830',
        'nx2android_revision':rev,'game_version':'1.4.3','game_build_id':'277178b7dba1b6d4949a84778d4abc58',
        'game_data_included':False,'game_shaders_built':False,'device_tested':False,
        'hdr_math_compiled':True,'hdr_render_path_implemented':True,'hdr_game_integration':'requires validated shader/data package','hdr_display_tested':False,
        'mobile_render_size':[960,540],'canvas':[1280,720],
        'mobile_optimizations_fully_preserved':False,
        'artifacts':{str(x.relative_to(out)):hashlib.sha256(x.read_bytes()).hexdigest() for x in
                     (apk,out/'host/libdmhost.so',hdr/'totk-hdr-probe',hdr/'hdr_probe.spv')},
    }
    (out/'build-status.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))

if __name__=='__main__': main()
