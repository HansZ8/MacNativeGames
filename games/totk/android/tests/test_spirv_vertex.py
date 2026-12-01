"""Exercise the production vertex-interface adapter and validate its SPIR-V."""
from pathlib import Path
import struct, subprocess, tempfile, unittest
ROOT=Path(__file__).resolve().parents[5]
BACKEND=ROOT/'nx2android/nxnative/dm/android'
SHADER_TOOLS=ROOT/'RhythmHeavenGroove/toolchains/sdk/ndk/27.2.12479018/shader-tools/darwin-x86_64'
HARNESS=r'''
#include <stdio.h>
#include "gfx_vk_spirv_vertex.h"
int main(int argc,char **argv){
 if(argc!=3)return 2;
 FILE *f=fopen(argv[1],"rb");if(!f)return 3;
 fseek(f,0,SEEK_END);long bytes=ftell(f);rewind(f);
 uint32_t *w=malloc(bytes);if(fread(w,1,bytes,f)!=(size_t)bytes)return 4;fclose(f);
 uint32_t n=0,*out=dm_spv_vertex_inputs(w,bytes/4,13,&n);free(w);if(!out)return 5;
 f=fopen(argv[2],"wb");if(!f)return 6;int ok=fwrite(out,4,n,f)==n;fclose(f);free(out);return ok?0:7;
}
'''
def instructions(blob):
 w=struct.unpack('<%dI'%(len(blob)//4),blob);i=5
 while i<len(w):
  n=w[i]>>16;yield w[i]&65535,w[i+1:i+n];i+=n

def input_classes(blob):
 ins=list(instructions(blob));types={a[0]:(op,a[1:]) for op,a in ins if 19<=op<=39}
 locs={a[0]:a[2] for op,a in ins if op==71 and a[1]==30}
 result={}
 for op,a in ins:
  if op==59 and a[2]==1 and a[1] in locs:
   ty=types[a[0]][1][1]
   if types[ty][0]==23:ty=types[ty][1][0]
   result[locs[a[1]]]=types[ty]
 return result
class VertexAdapter(unittest.TestCase):
 def test_float_and_integer_fetch_preserve_register_bits(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'main.c').write_text(HARNESS)
   subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined','-I',str(BACKEND),str(p/'main.c'),'-o',str(p/'adapter')],check=True)
   (p/'in.vert').write_text('''#version 450
layout(location=0) in vec4 raw;
layout(location=1) in uvec4 converted;
void main(){gl_Position=vec4(raw.x,raw.y,raw.z,raw.w)+uintBitsToFloat(converted);}
''')
   subprocess.run([str(SHADER_TOOLS/'glslc'),'-O0',str(p/'in.vert'),'-o',str(p/'in.spv')],check=True)
   subprocess.run([str(p/'adapter'),str(p/'in.spv'),str(p/'out.spv')],check=True,timeout=20)
   subprocess.run([str(SHADER_TOOLS/'spirv-val'),'--target-env','vulkan1.1',str(p/'out.spv')],check=True,timeout=20)
   original=(p/'in.spv').read_bytes();adapted=(p/'out.spv').read_bytes()
   self.assertEqual(input_classes(original),{0:(22,(32,)),1:(21,(32,0))})
   self.assertEqual(input_classes(adapted),{0:(21,(32,0)),1:(22,(32,))})
   self.assertGreater(sum(op==124 for op,_ in instructions(adapted)),sum(op==124 for op,_ in instructions(original)))
   self.assertFalse(any(op in (109,110,111,112) for op,_ in instructions(adapted)))
if __name__=='__main__':unittest.main()
