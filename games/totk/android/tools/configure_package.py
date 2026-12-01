#!/usr/bin/env python3
"""Edit the delivered HDR/mobile preset before install: key=value arguments.
Example: python3 configure.py peak_nits=auto paper_white_nits=200 exposure=0.5
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

PARAMS={
 'headroom':('TOTK_HDR_HEADROOM',1,16),
 'peak_nits':('TOTK_HDR_PEAK_NITS',80,10000),'paper_white_nits':('TOTK_HDR_PAPER_WHITE_NITS',80,500),
 'game_white':('TOTK_HDR_GAME_WHITE',.25,4),'ui_white':('TOTK_HDR_UI_WHITE',.25,4),
 'exposure':('TOTK_HDR_EXPOSURE',-3,3),'highlights':('TOTK_HDR_HIGHLIGHTS',.25,2),'shadows':('TOTK_HDR_SHADOWS',.25,2),
 'contrast':('TOTK_HDR_CONTRAST',.5,1.5),'saturation':('TOTK_HDR_SATURATION',0,2),'bloom':('TOTK_HDR_BLOOM',0,2),
 'sdr_pivot':('TOTK_HDR_SDR_PIVOT',0,.6),'hue':('TOTK_HDR_HUE',0,1),'purity':('TOTK_HDR_PURITY',0,1),
 'vanilla_saturation':('TOTK_HDR_VANILLA_SATURATION',0,1),
 'texture_budget_mb':('TOTK_TEX_EVICT_MB',64,4096),'phone_gyro':('TOTK_PHONE_GYRO',0,1),
}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('settings',nargs='*');a=p.parse_args()
 if not a.settings:print(json.dumps({k:{'min':v[1],'max':v[2]} for k,v in PARAMS.items()},indent=2));return
 root=Path(__file__).resolve().parent;path=root/'data/env.txt';lines=path.read_text().splitlines()
 updates={}
 for entry in a.settings:
  key,sep,value=entry.partition('=')
  if not sep or key not in PARAMS:p.error('unknown key; run without arguments for options')
  env,lo,hi=PARAMS[key]
  if key in ('peak_nits','headroom') and value=='auto':updates[env]=None;continue
  try:x=float(value)
  except ValueError:p.error(f'{key}: not a number')
  if not math.isfinite(x) or not lo<=x<=hi:p.error(f'{key}: must be in [{lo},{hi}]')
  if key=='phone_gyro' and x not in (0,1):p.error('phone_gyro must be 0 or 1')
  updates[env]=format(x,'.9g')
 lines=[line for line in lines if line.partition('=')[0] not in updates]
 lines += [f'{k}={v}' for k,v in updates.items() if v is not None]
 path.write_text('\n'.join(lines)+'\n')
 manifest=root/'package.json';m=json.loads(manifest.read_text());m['critical_sha256']['data/env.txt']=hashlib.sha256(path.read_bytes()).hexdigest();manifest.write_text(json.dumps(m,indent=2)+'\n')
 print('Updated. Run install.py to apply; restart the game for preset changes.')
if __name__=='__main__':main()
