#!/usr/bin/env python3
"""Merge a strict base, device subgroup overrides and authenticated HDR modules."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import mmap
from pathlib import Path
import struct

COUNTER=0x1eee2726aae7493e
HDR={0x0ac9a54938974396,0xac58fc18eda5f387}

def load(path,stack):
    manifest=json.loads(Path(str(path)+'.manifest.json').read_text())
    if manifest.get('float_policy')!='strict' or manifest.get('failed'):
        raise ValueError(f'{path}: not a successful strict build')
    data=stack.enter_context(mmap.mmap(stack.enter_context(path.open('rb')).fileno(),0,access=mmap.ACCESS_READ))
    magic,version,count=struct.unpack_from('<4sII',data)
    if magic!=b'DMSV' or version!=1:raise ValueError('Invalid DMSV header')
    rows={}
    for i in range(count):
        key,stage,so,sn,ro,rn,pad=struct.unpack_from('<Q6I',data,12+i*32)
        if key in rows or so+sn>len(data) or ro+rn>len(data):raise ValueError('Invalid DMSV table')
        rows[key]=(stage,data,so,sn,ro,rn)
    return rows,manifest

def write(path,rows):
    tmp=path.with_suffix('.tmp')
    try:
        with tmp.open('wb') as out:
            out.write(struct.pack('<4sII',b'DMSV',1,len(rows)));out.write(bytes(32*len(rows)));table=[]
            for key,(stage,data,so,sn,ro,rn) in sorted(rows.items()):
                out.write(bytes((-out.tell())%4));new_so=out.tell();out.write(data[so:so+sn])
                out.write(bytes((-out.tell())%4));new_ro=out.tell();out.write(data[ro:ro+rn])
                table.append(struct.pack('<Q6I',key,stage,new_so,sn,new_ro,rn,0))
            out.seek(12);out.write(b''.join(table))
        tmp.replace(path)
    finally:
        if tmp.exists():tmp.unlink()
    digest=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):digest.update(chunk)
    return {'file':str(path),'count':len(rows),'sha256':digest.hexdigest()}

def main():
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('subgroup',type=Path);p.add_argument('critical',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    with ExitStack() as stack:
        base,bm=load(a.base,stack);sub,sm=load(a.subgroup,stack);critical,cm=load(a.critical,stack)
        if set(critical)!=HDR|{COUNTER}:raise ValueError('Wrong critical module set')
        if not set(sub)<=set(base) or not set(critical)<=set(base):raise ValueError('Override key absent from base')
        if sm.get('host_subgroup_size')!=64 or any(m.get('gather_bias_precision')!=8 for m in (bm,sm,cm)):raise ValueError('Device adaptation settings differ')
        for key,row in {**sub,**critical}.items():
            if row[0]!=base[key][0]:raise ValueError('Override stage differs')
        common={**base,**sub};sdr={**common,COUNTER:critical[COUNTER]};hdr={**common,**critical}
        result={'float_policy':'strict','gather_bias_precision':8,'subgroup_override_keys':[f'{k:016x}' for k in sorted(sub)],'sources':[str(a.base),str(a.subgroup),str(a.critical)],'outputs':[]}
        for mode,rows in [('sdr',sdr),('hdr',hdr)]:
            path=a.out/f'shaders-{mode}-strict.dmsv'
            if path.resolve() in {a.base.resolve(),a.subgroup.resolve(),a.critical.resolve()}:raise ValueError('Cannot overwrite input')
            result['outputs'].append(write(path,rows))
        (a.out/'strict-packages.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
if __name__=='__main__':main()
