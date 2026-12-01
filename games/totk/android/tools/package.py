#!/usr/bin/env python3
"""Assemble the complete private APK + game data + installation/diagnostic tools.
Build/validation evidence is required; real-device validation stays explicitly pending.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
TITLE='0100F2C0115B6000'
PACKAGE='org.macnativegames.totk.android.experimental'

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 return h.hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--nx2android',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--host',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--probe',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
 p.add_argument('--version-code',type=int,default=720916);p.add_argument('--version-name',default='1.4.3-android-hdr.4')
 a=p.parse_args();nx=a.nx2android.resolve();work=a.work.resolve();out=a.out.resolve();ev=a.evidence.resolve()
 if out.exists():raise SystemExit(f'refusing to overwrite package: {out}')
 shaders=work/'shader/shaders-hdr.dmsv';validation=json.loads((ev/'shader-validation.json').read_text())
 if validation['failures'] or validation['shaders']!=28669 or validation['sha256']!=sha(shaders):raise SystemExit('shader validation missing, stale or failed')
 for module in ('main','subsdk0','sdk'):
  for suffix in ('.patched.bin','.fixups.tsv','.gates.tsv'):
   if not (work/'mobile-patched'/(module+suffix)).is_file():raise SystemExit('missing rewritten module '+module+suffix)
 cuts=(work/'mobile-patched/main.cuts.tsv').read_text()
 if '277178b7dba1b6d4949a84778d4abc58' not in cuts or '0x585e48\t' not in cuts or '0x585e54\t' not in cuts:raise SystemExit('handheld patch evidence missing')
 os.environ.update(DM_GAME=TITLE,DM_GAMES_FIRST='1',DM_GAMES_DIR=str(work/'profiles'))
 sys.path[:0]=[str(nx),str(nx/'nxnative/dm/android/tools')]
 from porter import datapack
 import android_profile
 profile=android_profile.load(TITLE)
 out.mkdir(parents=True)
 private=work/'private-signing.json'
 subprocess.run([sys.executable,str(nx/'nxnative/dm/android/apk/mkapk.py'),str(a.host.resolve()),str(out/'TOTK-Android-HDR-arm64.apk'),str(private),
  '--release','--package',PACKAGE,'--label','Tears of the Kingdom','--lib','dmhost','--landscape','--min-sdk','31','--version-code',str(a.version_code),'--version-name',a.version_name],check=True)
 env=['TOTK_HDR=1','TOTK_MOBILE=1','TOTK_MIP_DROP=1','TOTK_TEX_EVICT=1','TOTK_TEX_EVICT_MB=768','TOTK_PHONE_GYRO=1','DM_RENDER_SCALE=1','DM_FPS_TARGET=60','DM_OPMODE=0']
 man=datapack.build(out/'data',profile=profile,version='v720896',display='1.4.3',patched=work/'mobile-patched',romfs=work/'RomFS',shaders=shaders,language='zh-CN',package=PACKAGE,env=env,progress=lambda s:print(s,flush=True))
 with (out/'data/settings.txt').open('a') as f:f.write('hdr=1\n')
 for src,name in [(ROOT/'tools/install_package.py','install.py'),(ROOT/'tools/configure_package.py','configure.py'),(ROOT/'tools/launch_save.py','launch_save.py'),(nx/'porter/adb.py','device_adb.py')]:shutil.copy2(src,out/name)
 diagnostic=out/'diagnostics';diagnostic.mkdir()
 for name in ('totk-hdr-probe','hdr_probe.spv','LICENSE.renodx'):shutil.copy2(a.probe/name,diagnostic/name)
 reports=out/'validation';reports.mkdir()
 for path in ev.glob('*.json'):shutil.copy2(path,reports/path.name)
 shutil.copy2(nx/'nxnative/LICENSE',out/'LICENSE.nxnative')
 shutil.copy2(ROOT.parent/'third_party/d2r_gfx/gfx/nvn/LICENSE.renodx',out/'LICENSE.renodx')
 critical=['TOTK-Android-HDR-arm64.apk','data/shaders.dmsv','data/env.txt','diagnostics/totk-hdr-probe','diagnostics/hdr_probe.spv','install.py','configure.py','launch_save.py','device_adb.py']
 critical += [str(p.relative_to(out)) for p in (out/'data/mods').glob('*') if p.is_file()]
 status={'package':PACKAGE,'game':'TOTK 1.4.3','target':'Snapdragon 8 Elite / Adreno 830','data_files':man['files'],'data_bytes':man['bytes'],
  'status':'complete-build-candidate; target-device-validation-pending','game_data_included':True,'game_shader_count':28669,
  'features':['scene HDR + FP16 companions + HDR10 presentation','linear touch-UI composition','HDR toggle and configurable grading',
   '960x540 handheld rendering on 1280x720 canvas','TOTK frame-step and visibility fixes','large-texture mip reduction','fence-safe texture eviction',
   'bounded upload scratch retention','phone gyro with original 200 Hz fusion','existing Android controls/haptics/pacing/pipeline cache'],
  'device_tested':False,'hdr_display_tested':False,'critical_sha256':{n:sha(out/n) for n in critical}}
 (out/'package.json').write_text(json.dumps(status,indent=2)+'\n')
 (out/'使用说明.txt').write_text('''TOTK 1.4.3 Android HDR — 骁龙 8 Elite / Adreno 830

这是包含 APK、完整游戏数据与着色器的本地构建候选包。
已完成本机编译、着色器合法性和 HDR 算法对照；尚未在目标手机运行。

统一安装：
  python3 install.py --launch
需要电脑上的 adb，以及手机开启 USB 调试或已配对的无线调试。
安装器先执行目标 GPU 测试，再安装并传输数据，可中断后重跑续传。
不会卸载已有应用；同签名更新保留存档与已有设置。

统一验收：
  标题、加载存档、室外移动/战斗、菜单、触控与陀螺仪、休眠恢复，
  HDR 与 SDR 切换，以及连续运行的帧率、内存、温度。
  结束后运行：python3 install.py --collect
结果保存在 device-validation/；日志能证明 HDR 路径执行，画面仍需实际观察。

默认场景 960×540，1280×720 画布，最高 60 fps；暂停菜单提供 HDR/SDR 切换。
HDR 峰值优先取系统报告值，无有效值时暂用 1000 nits；纸白默认 200 nits。
手动标定：python3 configure.py peak_nits=1200 paper_white_nits=200
恢复自动峰值：python3 configure.py peak_nits=auto
所有参数范围：python3 configure.py
参数修改后重新运行安装器并重启游戏；暂停菜单开关会保留。
手机陀螺仪用于触控游玩，连接手柄、暂停或切到后台时停止。
本包锁定掌机画布，避免切换底座模式破坏手机渲染尺寸。
''',encoding='utf-8')
 print(json.dumps({k:v for k,v in status.items() if k!='critical_sha256'},indent=2))

if __name__=='__main__':main()
