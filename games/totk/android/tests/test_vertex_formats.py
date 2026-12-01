"""Check production NVN vertex format mapping independently of shader declaration."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
class VertexFormats(unittest.TestCase):
 def test_integer_payloads_never_use_float_fetch(self):
  s=(ROOT/'nx2android/nxnative/dm/android/gfx_vk_exec.c').read_text();a=s.index('static VkFormat vertex_format(');b=s.index('static uint32_t vertex_numeric_class',a)
  code='''#include <vulkan/vulkan_core.h>
#include <assert.h>
typedef struct {VkFormat vk;} vkfmt_t;
static const vkfmt_t *vk_fmt(int f){
 static vkfmt_t v;
 switch(f){case 0xb:v.vk=VK_FORMAT_R32_UINT;break;case 0xc:v.vk=VK_FORMAT_R32_SINT;break;
 case 0x2f:v.vk=VK_FORMAT_R32G32B32A32_UINT;break;case 0x2e:v.vk=VK_FORMAT_R32G32B32A32_SFLOAT;break;
 default:return 0;}return &v;}
'''+s[a:b]+'''
int main(void){
 for(int declared_int=0;declared_int<2;declared_int++){
 assert(vertex_format(0xb,declared_int,0)==VK_FORMAT_R32_UINT);
 assert(vertex_format(0xc,declared_int,1)==VK_FORMAT_R32_SINT);
 assert(vertex_format(0x2f,declared_int,0)==VK_FORMAT_R32G32B32A32_UINT);
 assert(vertex_format(0x23,declared_int,0)==VK_FORMAT_R32G32B32_UINT);
 assert(vertex_format(0x2e,declared_int,0)==VK_FORMAT_R32G32B32A32_SFLOAT);
 }
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'t.c').write_text(code)
   subprocess.run(['clang','-Wall','-Wextra','-Werror','-I',str(ROOT/'nx2android/nxnative/dm/third_party/vulkan-headers/include'),str(p/'t.c'),'-o',str(p/'t')],check=True)
   subprocess.run([str(p/'t')],check=True)
if __name__=='__main__':unittest.main()
