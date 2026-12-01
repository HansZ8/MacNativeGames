#!/usr/bin/env python3
"""Materialize MacNativeGames' indexed RomFS for the Android file-based host.
All paths and ranges are checked before creating files. Resume only files whose
bytes match the indexed source; never infer completion from file size alone.
"""
import argparse
import json
import os
from pathlib import Path, PurePosixPath

CHUNK=4*1024*1024

def unpack(blob,index,dest):
    rows=json.loads(index.read_text())['files']; total=blob.stat().st_size
    seen=set()
    for r in rows:
        path=PurePosixPath(r['path']); off=r['offset']; size=r['size']
        if path.is_absolute() or '..' in path.parts or not path.parts or '\\' in str(path): raise ValueError(f'invalid path: {path}')
        if str(path) in seen: raise ValueError(f'duplicate path: {path}')
        seen.add(str(path))
        if not isinstance(off,int) or not isinstance(size,int) or off<0 or size<0 or off+size>total: raise ValueError(f'invalid range: {path}')
    dest.mkdir(parents=True,exist_ok=True); root=dest.resolve()
    with blob.open('rb') as src:
        for n,r in enumerate(rows,1):
            target=dest/r['path']
            if not target.resolve().is_relative_to(root): raise ValueError('destination contains escaping symlink')
            target.parent.mkdir(parents=True,exist_ok=True)
            src.seek(r['offset']); left=r['size']; same=target.is_file() and target.stat().st_size==left
            if same:
                with target.open('rb') as old:
                    while left:
                        b=src.read(min(left,CHUNK)); left-=len(b)
                        if not b: raise EOFError(r['path'])
                        if old.read(len(b))!=b: same=False; break
            if not same:
                src.seek(r['offset']); left=r['size']; tmp=target.with_name(target.name+'.partial')
                with tmp.open('wb') as out:
                    while left:
                        b=src.read(min(left,CHUNK))
                        if not b: raise EOFError(r['path'])
                        out.write(b); left-=len(b)
                os.replace(tmp,target)
            if n%1000==0: print(f'{n}/{len(rows)} files',flush=True)
    print(f'complete: {len(rows)} files',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('blob',type=Path);p.add_argument('index',type=Path);p.add_argument('dest',type=Path)
    a=p.parse_args(); unpack(a.blob,a.index,a.dest)
