#!/usr/bin/env python3
"""Capture GPU pass outputs without screenshots; analyse captures without a device.
This is a device-backed capture harness, NOT standalone GPU command replay.
"""
import argparse, hashlib, json, math, re, struct, subprocess, sys, time
from pathlib import Path

META = re.compile(r"pass dump (\d+) is the submission's pass (-?\d+) attachment (\d+) \(present (\d+)\)")
FILE = re.compile(r'pass dump (\d+): (depth )?(\d+)x(\d+) format (\d+).*? → [^\n]+/pass_\d+\.ppm')

def manifest(text):
    meta = {int(n): {'pass': int(p), 'attachment': int(a), 'present': int(f)} for n,p,a,f in META.findall(text)}
    for n,mip,layer in re.findall(r'\[capture\] texture index=(\d+) mip=(\d+) layer=(\d+)',text):
        if int(n) in meta:meta[int(n)].update(mip=int(mip),layer=int(layer))
    return [dict(meta[int(n)], index=int(n), width=int(w), height=int(h), format=int(fmt), depth=bool(depth))
            for n,depth,w,h,fmt in FILE.findall(text) if int(n) in meta]

def ppm_stats(path):
    data=path.read_bytes(); parts=data.split(b'\n',3)
    if len(parts)!=4 or parts[0]!=b'P6' or parts[2]!=b'255': raise ValueError(f'Unsupported PPM: {path}')
    w,h=map(int,parts[1].split()); pixels=parts[3]
    if len(pixels)!=w*h*3: raise ValueError(f'Truncated PPM: {path}')
    return {'width':w,'height':h,'sha256':hashlib.sha256(data).hexdigest(),
            'zero_channel_fraction':pixels.count(0)/len(pixels), 'max_channel':max(pixels),
            'mean_encoded_channel':sum(pixels)/len(pixels)}

def raw_stats(path, fmt):
    """Decode supported float attachments without preview clamping or normalization."""
    data=path.read_bytes()
    if fmt==97: values=(v[:3] for v in struct.iter_unpack('<4e',data))
    elif fmt in (100,126): values=struct.iter_unpack('<f',data)
    elif fmt==76: values=struct.iter_unpack('<e',data)
    elif fmt==122:
        def ufloat(v,bits):
            exp=v>>bits;mant=v&((1<<bits)-1)
            if exp==31:return math.inf if mant==0 else math.nan
            return math.ldexp(mant,-14-bits) if exp==0 else math.ldexp(1+mant/(1<<bits),exp-15)
        values=((ufloat(v&2047,6),ufloat((v>>11)&2047,6),ufloat(v>>22,5)) for v, in struct.iter_unpack('<I',data))
    else:return {'decoded':False,'format':fmt}
    count=bad=above=0;total=0.;lo=math.inf;hi=-math.inf
    for pixel in values:
        for value in pixel:
            if not math.isfinite(value):bad+=1;continue
            count+=1;total+=value;lo=min(lo,value);hi=max(hi,value);above+=value>1
    return {'decoded':True,'finite_channels':count,'nonfinite_channels':bad,'channels_above_one':above,
            'minimum':lo if count else None,'maximum':hi if count else None,'mean':total/count if count else None}

def analyse(folder):
    report=json.loads((folder/'report.json').read_text())
    for shot in report.get('captures',[]):
        for item in shot['images']:
            item['statistics']=ppm_stats(folder/item['file'])
            if (item['width'],item['height']) != (item['statistics']['width'],item['statistics']['height']):
                raise ValueError('Image dimensions disagree with GPU capture log')
            if item.get('raw_file'):item['raw_statistics']=raw_stats(folder/item['raw_file'],item['format'])
    report['analysis_note']='Encoded/clamped previews only. Black pixels are not automatically a rendering error; depth previews are normalized. Not a physical HDR luminance measurement.'
    (folder/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path);p.add_argument('--analyse',action='store_true')
    p.add_argument('--serial');p.add_argument('--scene',default='current-user-position')
    p.add_argument('--package',default='org.macnativegames.totk.android.experimental')
    p.add_argument('--launch',action='store_true');p.add_argument('--scene-marker',help='required fresh-log regex after automatic loading')
    p.add_argument('--save-index',type=int,default=0)
    p.add_argument('--boot-delay',type=float,default=45)
    p.add_argument('--press-delay',type=float,default=5)
    p.add_argument('--min-draws',type=int,default=400,help='minimum draws in the latest replay window after launch; excludes title/menu workloads')
    p.add_argument('--samples',type=int,default=1);p.add_argument('--interval',type=float,default=2)
    p.add_argument('--sizes',default='1152x648,1280x720');p.add_argument('--skip',type=int,default=0)
    p.add_argument('--attachments',type=lambda s:int(s,0),default=255,help='color attachment bitmask; 0x8 selects attachment 3 for same-frame normal tracking')
    p.add_argument('--no-depth',action='store_true',help='omit depth snapshots to reserve capture slots for the selected color targets')
    p.add_argument('--texture',default='0',help='pool+offset from this process trace; never reuse across launches')
    p.add_argument('--legacy-capture',action='store_true',help='accept stable file records on hosts lacking an explicit completion marker')
    p.add_argument('--timeout',type=float,default=60)
    a=p.parse_args()
    if a.analyse: analyse(a.out);return 0
    if not re.fullmatch(r'[\w.]+',a.package):p.error('Invalid package')
    if not re.fullmatch(r'(?:\d+x\d+)(?:,\d+x\d+)*|0',a.sizes):p.error('Invalid sizes')
    if not re.fullmatch(r'0|0x[0-9a-fA-F]+\+(?:0x)?[0-9a-fA-F]+',a.texture):p.error('Invalid texture address')
    if not 1<=a.samples<=100 or a.skip<0 or not 0<=a.interval<=60 or not 1<=a.timeout<=300:p.error('Invalid capture limits')
    if not 0<=a.attachments<=255:p.error('Invalid attachment mask')
    if a.launch and (not a.scene_marker or a.texture!='0'):p.error('--launch requires --scene-marker and cannot use a prior process texture address')
    marker=re.compile(a.scene_marker) if a.scene_marker else None
    a.out.mkdir(parents=True,exist_ok=False)
    adb=['adb']+(['-s',a.serial] if a.serial else [])
    root=f'/sdcard/Android/data/{a.package}/files'
    def cmd(*args):return subprocess.check_output(adb+list(args),stderr=subprocess.PIPE,timeout=20).decode(errors='replace')
    def log():return cmd('shell','cat',root+'/log.txt')
    def control(values):
        payload=''.join(f'env {k}={v}\n' for k,v in values.items())
        subprocess.run(adb+['shell',f'cat >> {root}/debug-control.txt'],input=payload.encode(),check=True,timeout=20,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    report={'status':'running','scene':a.scene,'scene_identity':'user label; not inferred from pixels','captures':[], 'standalone_replay':False,'screenshots':0}
    armed=False
    try:
        if a.launch:
            call=[sys.executable,str(Path(__file__).with_name('launch_save.py')),'--package',a.package,'--report',str(a.out/'launch.json')]
            call+=['--verify-running','--save-index',str(a.save_index),'--boot-delay',str(a.boot_delay),'--press-delay',str(a.press_delay)]
            if a.serial:call+=['--serial',a.serial]
            subprocess.run(call,check=True)
            deadline=time.monotonic()+a.timeout
            while True:
                current=log();windows=re.findall(r'replay per frame \(last \d+\): (\d+) draws',current)
                if marker.search(current) and windows and int(windows[-1])>=a.min_draws:break
                if time.monotonic()>deadline:raise RuntimeError('Scene marker not reached; refusing blind extra button presses')
                time.sleep(2)
        if not cmd('shell','pidof',a.package).strip():raise RuntimeError('Game is not running')
        focus=cmd('shell','dumpsys','window')
        if not any('mCurrentFocus=' in line and a.package in line for line in focus.splitlines()):raise RuntimeError('Game is not foreground')
        (a.out/'settings.txt').write_text(cmd('shell','cat',root+'/settings.txt'))
        report['package_version']=cmd('shell','dumpsys','package',a.package).split('versionName=',1)[-1].splitlines()[0].strip()
        for sample in range(a.samples):
            before=log();armed=True
            control({'DM_VK_TEXDUMP':a.texture,'DM_VK_PASSDUMP_SIZE':a.sizes,'DM_VK_PASSDUMP_SKIP':a.skip,
                     'DM_VK_PASSDUMP_DEPTH':int(not a.no_depth),'DM_VK_PASSDUMP_ATTACHMENTS':a.attachments,'DM_VK_PASSDUMP_RAW':1,'DM_VK_PASSDUMP_FRAMES':1,'DM_VK_PASSDUMP':1})
            deadline=time.monotonic()+a.timeout;last=None;stable=0
            while True:
                now=log()
                if not now.startswith(before):raise RuntimeError('Log rotated or game restarted during capture')
                delta=now[len(before):];images=manifest(delta)
                signature=tuple((x['index'],x['present'],x['pass']) for x in images)
                stable=stable+1 if signature and signature==last else 0;last=signature
                done=re.search(r'\[capture\] complete count=(\d+)',delta)
                if done and int(done[1])!=len(images):raise RuntimeError('Missing capture file records')
                if images and (done or a.legacy_capture and stable>=3):break
                if time.monotonic()>deadline:raise RuntimeError('Capture timeout; no complete fresh GPU capture')
                time.sleep(1)
            masks = [int(value, 0) for value in re.findall(r'attachments (0x[0-9a-fA-F]+|[0-9]+)', delta)]
            if a.attachments != 255 and a.attachments not in masks:
                raise RuntimeError('Backend did not acknowledge attachment mask; update the APK')
            for item in images:
                if item['pass'] >= 0 and not item['depth'] and not (a.attachments & (1 << item['attachment'])):
                    raise RuntimeError('Backend captured an unrequested color attachment')
                if a.no_depth and item['depth']:
                    raise RuntimeError('Backend ignored --no-depth')
            folder=a.out/f'sample-{sample:03}';folder.mkdir();(folder/'gpu.log').write_text(delta)
            raw_sizes={int(n):int(size) for n,size in re.findall(r'\[capture\] raw index=(\d+) bytes=(\d+)',delta)}
            for item in images:
                name=f"pass_{item['index']:02}.ppm";dest=folder/name
                for attempt in range(3):
                    try:
                        cmd('pull',root+'/'+name,str(dest));stats=ppm_stats(dest)
                        if (stats['width'],stats['height'])!=(item['width'],item['height']):raise ValueError('Dimension mismatch')
                        break
                    except (subprocess.SubprocessError,ValueError,OSError):
                        if attempt==2:raise
                        time.sleep(1)
                item['file']=str(dest.relative_to(a.out));item['statistics']=stats
                if item['index'] in raw_sizes:
                    raw=Path(str(dest)+'.raw');cmd('pull',root+'/'+name+'.raw',str(raw))
                    if raw.stat().st_size!=raw_sizes[item['index']]:raise ValueError('Truncated raw attachment')
                    item['raw_file']=str(raw.relative_to(a.out));item['raw_sha256']=hashlib.sha256(raw.read_bytes()).hexdigest()
                if item['depth']:
                    cmd('pull',root+'/'+name+'.f32',str(dest)+'.f32')
                    if Path(str(dest)+'.f32').stat().st_size!=item['width']*item['height']*4:raise ValueError('Truncated raw depth')
            report['captures'].append({'completion':'explicit' if done else 'legacy-stable-records','images':images})
            print(f'Captured {sample+1}/{a.samples}: {len(images)} validated images',flush=True)
            if sample+1<a.samples:time.sleep(a.interval)
        report['status']='capture-complete';report['visual_acceptance']='not-assessed'
    except Exception as exc:
        report['status']='incomplete';report['error']=str(exc)
    finally:
        if armed:
            try:control({'DM_VK_PASSDUMP':0,'DM_VK_TEXDUMP':0,'DM_VK_PASSDUMP_SKIP':0,'DM_VK_PASSDUMP_DEPTH':0,'DM_VK_PASSDUMP_RAW':0})
            except Exception as exc:report['cleanup_error']=str(exc);report['status']='incomplete'
        (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    if report['status']=='capture-complete':analyse(a.out);return 0
    print(report.get('error',report.get('cleanup_error')),file=sys.stderr);return 1

if __name__=='__main__':sys.exit(main())
