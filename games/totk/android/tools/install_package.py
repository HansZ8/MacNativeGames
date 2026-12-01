#!/usr/bin/env python3
"""Install the complete private TOTK package on its Snapdragon 8 Elite target.
Run from the delivered folder. No uninstall: existing saves and settings survive.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time
from device_adb import Adb

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--device');p.add_argument('--adb',default=shutil.which('adb'));p.add_argument('--launch',action='store_true');p.add_argument('--collect',action='store_true',help='collect one combined diagnostic report without installing')
    a=p.parse_args();root=Path(__file__).resolve().parent;manifest=json.loads((root/'package.json').read_text());package=manifest['package'];data=root/'data';files=f'/sdcard/Android/data/{package}/files'
    if not a.adb:p.error('adb not found; install Android platform-tools or provide --adb')
    adb=Adb(a.adb,a.device);serial=adb.pick()
    if a.collect:
        out=root/'device-validation';out.mkdir(exist_ok=True)
        for name,cmd in [('log.txt',f'cat {shlex.quote(files+"/log.txt")}'),('memory.txt',f'dumpsys meminfo {package}'),('thermal.txt','dumpsys thermalservice'),('display.txt','dumpsys display')]:
            (out/name).write_text(adb.shell(cmd,check=False))
        log=(out/'log.txt').read_text();result={'serial':serial,'model':adb.prop('ro.product.model'),'gpu':adb.gpu(),
            'hdr_surface_observed':'HDR10 surface enabled' in log,'hdr_compose_observed':'authenticated scene compose active' in log,
            'hdr_float_capture_observed':'float canvas captured' in log,'visual_gameplay_verified':False,
            'errors':[s for s in log.splitlines() if '[RED]' in s or 'failed' in s.lower()]}
        (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2));return
    for name,want in manifest['critical_sha256'].items():
        if sha(root/name)!=want:raise RuntimeError(f'package integrity failure: {name}')
    probe=root/'diagnostics/totk-hdr-probe';spv=root/'diagnostics/hdr_probe.spv'
    adb.run('push',probe,'/data/local/tmp/totk-hdr-probe');adb.run('push',spv,'/data/local/tmp/totk-hdr-probe.spv')
    adb.shell('chmod 755 /data/local/tmp/totk-hdr-probe')
    probe_result=adb.shell('/data/local/tmp/totk-hdr-probe /data/local/tmp/totk-hdr-probe.spv')
    result=json.loads(probe_result)
    if not result.get('scene_math_pass'):raise RuntimeError('target GPU shader probe failed')
    (root/'gpu-probe-result.json').write_text(json.dumps(result,indent=2)+'\n')
    free=adb.free_bytes();existing=adb.remote_sizes(files)
    needed=manifest['data_bytes']-sum(existing.values())
    if free is not None and needed>free:raise RuntimeError(f'need {needed/2**30:.1f} GiB more; available {free/2**30:.1f} GiB')
    adb.install(root/'TOTK-Android-HDR-arm64.apk',package,replace_signer=False)
    adb.prepare_app_files(package)
    def progress(done,total,note):
        now=time.monotonic()
        if now-progress.last>5:print(f'{done/2**30:.2f}/{total/2**30:.2f} GiB: {note}',flush=True);progress.last=now
    progress.last=0
    adb.push_tree(data,files,keep=('settings.txt',),skip=('nx2a-data.json',),verify=lambda rel:not rel.startswith('RomFS/'),progress=progress)
    # A successful transport exit alone is not completion. Compare every file
    # before writing the device's completion manifest; retain player settings.
    actual=adb.remote_sizes(files)
    missing=[str(p.relative_to(data)) for p in data.rglob('*') if p.is_file()
             and p.name not in ('nx2a-data.json','settings.txt')
             and actual.get(p.relative_to(data).as_posix())!=p.stat().st_size]
    if missing:
        (root/'incomplete-transfer.json').write_text(json.dumps(missing,indent=2)+'\n')
        raise RuntimeError(f'{len(missing)} files missing or wrong size on device; rerun installation')
    adb.push_file(data/'nx2a-data.json',files+'/nx2a-data.json')
    print('Installed. Saves and existing settings were retained.')
    if a.launch:print(adb.shell(f'am start -n {package}/android.app.NativeActivity'))
    print('After the combined gameplay test: python3 install.py --collect')

if __name__=='__main__':main()
