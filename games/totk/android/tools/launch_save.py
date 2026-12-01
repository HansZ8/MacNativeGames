#!/usr/bin/env python3
"""Launch an Android game, then send a delayed sequence of confirmation keys.

The default flow is TOTK: title -> save slot -> load confirmation. No screenshots
are taken. Successful completion means the ADB commands completed; the game log
or a final visual check is still needed to establish successful scene rendering.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

PACKAGE='org.macnativegames.totk.android.experimental'

def delay(value):
    try: n=float(value)
    except ValueError: raise argparse.ArgumentTypeError('delay must be a number')
    if not math.isfinite(n) or n<0: raise argparse.ArgumentTypeError('delay must be finite and nonnegative')
    return n

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--adb',default='adb',help='Android platform-tools adb executable')
    p.add_argument('--serial',help='adb device serial; omit only when adb selects a single device')
    p.add_argument('--package',default=PACKAGE)
    p.add_argument('--activity',default='android.app.NativeActivity')
    p.add_argument('--boot-delay',type=delay,default=30,help='seconds after launch before the first key (default: 30)')
    p.add_argument('--press-delay',type=delay,default=2,help='seconds between completed keys (default: 2)')
    p.add_argument('--load-delay',type=delay,default=30,help='seconds after the final key (default: 30)')
    p.add_argument('--presses',type=int,default=3)
    p.add_argument('--save-index',type=int,default=0,help='zero-based save-list selection; 0 keeps the current first slot')
    p.add_argument('--select-before',type=int,default=2,help='confirmation number before which to move down the save list')
    p.add_argument('--keycode',type=int,default=97,help='97 is Android BUTTON_B, the right face button mapped to Nintendo A')
    p.add_argument('--input-source',choices=('gamepad','keyboard','dpad'),default='gamepad')
    p.add_argument('--short-press',action='store_true',help='omit the default 500 ms long press; short presses can be missed by a polled game')
    p.add_argument('--no-launch',action='store_true',help='send keys to the already running foreground app')
    p.add_argument('--no-stop',action='store_true',help='launch without force-stopping first')
    p.add_argument('--verify-running',action='store_true',help='stop before input if the game process has exited')
    p.add_argument('--report',type=Path,help='write command timings and completion status to JSON')
    p.add_argument('--dry-run',action='store_true',help='print the sequence without connecting or waiting')
    return p

def main(argv=None,run=subprocess.run,sleep=time.sleep,monotonic=time.monotonic):
    p=parser();a=p.parse_args(argv)
    if not re.fullmatch(r'[A-Za-z0-9_.]+',a.package) or not re.fullmatch(r'[A-Za-z0-9_.$]+',a.activity):p.error('invalid package or activity name')
    if not 1<=a.presses<=100 or not 0<=a.keycode<=1000:p.error('presses must be 1..100 and keycode 0..1000')
    if not 0<=a.save_index<=30 or not 1<=a.select_before<=a.presses:p.error('invalid save selection')
    adb=shutil.which(a.adb) or a.adb
    prefix=[adb]+(['-s',a.serial] if a.serial else [])
    started=monotonic();report={'status':'running','package':a.package,'serial':a.serial,'steps':[]}
    def log(s):print(f'[{monotonic()-started:6.1f}s] {s}',flush=True)
    def command(args):
        log(' '.join(args));item={'elapsed_seconds':round(monotonic()-started,3),'args':args};report['steps'].append(item)
        if not a.dry_run:
            r=run(prefix+args,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=30)
            item['stdout']=r.stdout.strip()
        item['completed']=True
    def wait(seconds,label):
        log(f'{label}: {seconds:g}s')
        if seconds and not a.dry_run:sleep(seconds)
    code=0
    try:
        if not a.dry_run:
            r=run(prefix+['get-state'],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=15)
            if r.stdout.strip()!='device':raise RuntimeError('ADB device is not ready')
        if not a.no_launch:
            if not a.no_stop:command(['shell','am','force-stop','--user','0',a.package])
            command(['shell','am','start','-W','-n',a.package+'/'+a.activity])
        wait(a.boot_delay,'Wait for title')
        key=['shell','input',a.input_source,'keyevent']+([] if a.short_press else ['--longpress'])+[str(a.keycode)]
        for i in range(a.presses):
            if a.verify_running:command(['shell','pidof',a.package])
            if i+1==a.select_before:
                for _ in range(a.save_index):
                    if a.verify_running:command(['shell','pidof',a.package])
                    command(['shell','input',a.input_source,'keyevent','--longpress','20'])
                    wait(max(.7,a.press_delay),'Save selection transition')
            log(f'Confirmation {i+1}/{a.presses}');command(key)
            if i+1<a.presses:wait(a.press_delay,'Wait for menu transition')
        wait(a.load_delay,'Wait for save loading')
        report['status']='dry-run' if a.dry_run else 'input-sequence-completed'
        log(report['status'])
    except (subprocess.CalledProcessError,subprocess.TimeoutExpired,OSError,RuntimeError) as e:
        report['status']='failed';report['error']=str(e)
        if getattr(e,'stderr',None):report['stderr']=e.stderr.strip()
        print('Failed: '+report.get('stderr',str(e)),file=sys.stderr);code=1
    except KeyboardInterrupt:
        report['status']='interrupted';code=130
    finally:
        report['elapsed_seconds']=round(monotonic()-started,3)
        if a.report:
            a.report.parent.mkdir(parents=True,exist_ok=True)
            a.report.write_text(json.dumps(report,indent=2)+'\n')
    return code

if __name__=='__main__':sys.exit(main())
