"""Verify production mirror coordinates preserve destination and subresources."""
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[5]
DM=ROOT/'nx2android/nxnative/dm'
class MirrorCopy(unittest.TestCase):
 def test_each_axis_and_combined(self):
  source=(DM/'android/gfx_vk_exec.c').read_text()
  body=source[source.index('static void mirror_blit_source('):source.index('static void copy_t2t(')]
  harness=r"""
#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <vulkan/vulkan_core.h>
#include "nvn.h"
"""+body+r"""
int main(void){
 for(unsigned flags=0;flags<16;flags+=4){
  VkImageBlit r={.srcSubresource={1,2,3,1},.srcOffsets={{7,11,0},{39,27,1}},.dstSubresource={1,4,5,1},.dstOffsets={{2,3,0},{18,11,1}}};
  VkImageBlit before=r;mirror_blit_source(&r,flags);
  assert(r.srcOffsets[0].x==((flags&4)?39:7));
  assert(r.srcOffsets[1].x==((flags&4)?7:39));
  assert(r.srcOffsets[0].y==((flags&8)?27:11));
  assert(r.srcOffsets[1].y==((flags&8)?11:27));
  assert(r.srcOffsets[0].z==0 && r.srcOffsets[1].z==1);
  assert(!memcmp(&r.srcSubresource,&before.srcSubresource,sizeof r.srcSubresource));
  assert(!memcmp(&r.dstSubresource,&before.dstSubresource,sizeof r.dstSubresource));
  assert(!memcmp(r.dstOffsets,before.dstOffsets,sizeof r.dstOffsets));
 }
}
"""
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'test.c').write_text(harness)
   subprocess.run(['clang','-Wall','-Wextra','-Werror','-I',str(DM/'third_party/vulkan-headers/include'),'-I',str(DM/'gfx/nvn/include'),str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
