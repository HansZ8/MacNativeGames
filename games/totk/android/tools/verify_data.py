#!/usr/bin/env python3
"""Compare every delivered RomFS file to its original indexed image bytes."""
import argparse,hashlib,json
from pathlib import Path,PurePosixPath

def main():
 p=argparse.ArgumentParser();p.add_argument('--blob',type=Path,required=True);p.add_argument('--index',type=Path,required=True);p.add_argument('--data',type=Path,required=True);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
 index=json.loads(a.index.read_text());h=hashlib.sha256()
 with a.blob.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 if h.hexdigest()!=index['romfs_sha256']:raise RuntimeError('original image hash mismatch')
 total=0
 with a.blob.open('rb') as blob:
  for i,row in enumerate(index['files'],1):
   path=PurePosixPath(row['path'])
   if path.is_absolute() or '..' in path.parts:raise ValueError('invalid indexed path')
   f=a.data/path
   if f.stat().st_size!=row['size']:raise RuntimeError(f'size mismatch: {path}')
   blob.seek(row['offset']);left=row['size']
   with f.open('rb') as data:
    while left:
     n=min(left,1024*1024);b=blob.read(n);c=data.read(n)
     if len(b)!=n or b!=c:raise RuntimeError(f'content mismatch: {path}')
     left-=n
   total+=row['size']
   if i%20000==0:print(f'{i}/{len(index["files"])} files verified',flush=True)
 report={'passed':True,'files':len(index['files']),'file_bytes':total,'original_romfs_sha256':h.hexdigest(),'method':'every delivered byte compared to authenticated indexed source'}
 a.report.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
