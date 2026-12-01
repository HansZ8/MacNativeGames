"""Check vertex diagnostics against the production packed attribute layout."""
from pathlib import Path
import re,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
DM=ROOT/'nx2android/nxnative/dm'
class VertexTrace(unittest.TestCase):
 def test_nonzero_stream_uses_its_own_buffer_and_stride(self):
  source=(DM/'android/gfx_vk_exec.c').read_text()
  fn=source[source.index('static void trace_vertex_inputs('):source.index('static void trace_draw(')]
  types=(DM/'gfx/nvn/nvn_obj.h').read_text()
  va=re.search(r'typedef struct \{[^}]+\} va_st;',types).group()
  harness=r"""
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
"""+va+r"""
typedef struct {uint32_t local[3];} vkshader_t;
static struct {vkshader_t *sh[3];uint32_t vattr[16];struct {uint32_t stride,divisor;} vstream[16];struct {uint64_t address,size;} vbuf[16];} S;
static char log_line[512];
#define VKLOG(...) snprintf(log_line,sizeof log_line,__VA_ARGS__)
"""+fn+r"""
int main(void){
 vkshader_t shader={{1u<<8,0,0}};S.sh[0]=&shader;
 va_st a={.fmt=0x11,.offset=4,.stream=1};memcpy(&S.vattr[8],&a,4);
 S.vstream[0].stride=6;S.vbuf[0].address=0x1110;
 S.vstream[1].stride=24;S.vstream[1].divisor=3;S.vbuf[1].address=0x2220;S.vbuf[1].size=768;
 trace_vertex_inputs();
 assert(strstr(log_line,"stream 1") && strstr(log_line,"offset 4 format 0x11 stride 24 divisor 3 buffer 0x2220 +768"));
 a.stream=31;memcpy(&S.vattr[8],&a,4);trace_vertex_inputs();assert(strstr(log_line,"invalid stream 31"));
}
"""
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'test.c').write_text(harness)
   subprocess.run(['clang','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
