#!/usr/bin/env python3
"""Validate every bundled SPIR-V module and the descriptor reflection envelope."""
import argparse
import concurrent.futures
import hashlib
import json
import mmap
from pathlib import Path
import struct
import subprocess
import tempfile


def main():
    p=argparse.ArgumentParser();p.add_argument('bundle',type=Path);p.add_argument('--spirv-val',required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--jobs',type=int,default=6)
    a=p.parse_args(); failures=[]; rows=[];seen=set();hdr=[]
    with a.bundle.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
        magic,version,count=struct.unpack_from('<4sII',data)
        if magic!=b'DMSV' or version!=1 or len(data)<12+count*32:raise ValueError('invalid bundle header')
        for i in range(count):
            key,stage,so,sn,ro,rn,pad=struct.unpack_from('<Q6I',data,12+i*32)
            if key in seen or stage>5 or so<12+count*32 or sn%4 or sn<20 or so+sn>len(data) or ro+rn>len(data) or rn<20:raise ValueError('invalid table entry')
            seen.add(key);nb,nc,*_=struct.unpack_from('<5I',data,ro)
            if nb>96 or 20+nb*20+nc!=rn:raise ValueError(f'invalid reflection size {key:016x}')
            bindings=set()
            for j in range(nb):
                kind,desc,dim,flags,binding,n,reg,samp,fmt,off,sarg=struct.unpack_from('<BBBBHHhBBii',data,ro+20+20*j)
                if kind>15 or desc>7 or binding in bindings:raise ValueError(f'invalid descriptor {key:016x}')
                bindings.add(binding)
                if kind==15:hdr.append(f'{key:016x}')
            rows.append((key,so,sn))
        with tempfile.TemporaryDirectory(prefix='totk-spv-validation-') as tmp:
            def validate(row):
                key,offset,size=row;path=Path(tmp)/f'{key:016x}.spv';path.write_bytes(data[offset:offset+size])
                r=subprocess.run([a.spirv_val,'--target-env','vulkan1.1',str(path)],capture_output=True,text=True)
                path.unlink()
                return None if r.returncode==0 else {'key':f'{key:016x}','error':r.stderr.strip()}
            with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
                for i,result in enumerate(ex.map(validate,rows),1):
                    if result:failures.append(result)
                    if i%2000==0:print(f'{i}/{count} validated, {len(failures)} failures',flush=True)
        if sorted(hdr)!=['0ac9a54938974396','ac58fc18eda5f387']:failures.append({'error':'missing or unexpected HDR bindings','keys':hdr})
        report={'shaders':count,'validated':count-len(failures),'failures':failures,'hdr_shaders':hdr,'sha256':hashlib.sha256(data).hexdigest(),'scope':'SPIR-V and reflection only; no device execution'}
    a.report.write_text(json.dumps(report,indent=2)+'\n');print(f'{count} modules, {len(failures)} failures')
    raise SystemExit(bool(failures))

if __name__=='__main__':main()
