#!/usr/bin/env python3
"""Save the reviewed Android dependency changes as a reproducible source patch."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import subprocess

def main():
 p=argparse.ArgumentParser();p.add_argument('repo',type=Path);p.add_argument('out',type=Path);a=p.parse_args();repo=a.repo.resolve();a.out.mkdir(parents=True,exist_ok=True)
 def git(*args):return subprocess.check_output(['git','-C',str(repo),*args],text=True)
 base=git('rev-parse','HEAD').strip();tracked=git('diff','--name-only').splitlines();new=git('ls-files','--others','--exclude-standard').splitlines()
 paths=tracked+new
 if any(not (p.startswith('nxnative/dm/') or p=='porter/adb.py') for p in paths):raise SystemExit('unexpected dependency change outside dm/')
 patch=git('diff','--binary')
 for name in new:
  text=(repo/name).read_text();patch+=f'diff --git a/{name} b/{name}\nnew file mode 100644\n'
  patch+=''.join(difflib.unified_diff([],text.splitlines(keepends=True),fromfile='/dev/null',tofile='b/'+name))
 (a.out/'nx2android-totk-mobile-hdr.patch').write_text(patch)
 lock={'base':base,'patch_sha256':hashlib.sha256(patch.encode()).hexdigest(),'files':{name:hashlib.sha256((repo/name).read_bytes()).hexdigest() for name in sorted(paths)}}
 (a.out/'backend-source-lock.json').write_text(json.dumps(lock,indent=2)+'\n');print(f'{len(paths)} source files recorded')
if __name__=='__main__':main()
