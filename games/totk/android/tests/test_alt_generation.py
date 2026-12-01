"""Exercise production alternate-module cache with distinct experiment IDs."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
class AltGeneration(unittest.TestCase):
 def test_generation_is_part_of_module_identity(self):
  text=(ROOT/'nx2android/nxnative/dm/android/gfx_vk_shader.c').read_text()
  begin=text.index('VkShaderModule vk_shader_module(')
  end=text.index('    xo &= ~(1u << 31);',begin)
  code=r"""
#include <stdint.h>
#include <pthread.h>
#include <assert.h>
typedef uint64_t VkShaderModule;
typedef struct {int stage,depth_repl;VkShaderModule mod;uint32_t *spv;int nvar;struct {uint64_t um,im;uint32_t xo;int fd;uint32_t vi;VkShaderModule mod;} var[8];} vkshader_t;
static pthread_mutex_t g_sh_mu=PTHREAD_MUTEX_INITIALIZER;
static int loads;
static VkShaderModule alt_module(vkshader_t *s){(void)s;return 100+(++loads);}
"""+text[begin:end]+r"""
 return 0;
}
int main(void){
 uint32_t spv=1;vkshader_t s={.stage=1,.mod=9,.spv=&spv};
 assert(vk_shader_module(&s,0,0,0,0,0)==9 && loads==0);
 assert(vk_shader_module(&s,0,0,0x80000001u,0,0)==101);
 assert(vk_shader_module(&s,0,0,0x80000001u,0,0)==101 && loads==1);
 assert(vk_shader_module(&s,0,0,0x80000002u,0,0)==102 && loads==2);
 assert(vk_shader_module(&s,0,0,0,0,0)==9);
 assert(vk_shader_module(&s,0,0,0x80000001u,0,0)==101 && loads==2);
}
"""
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'test.c').write_text(code)
   subprocess.run(['clang','-Wall','-Wextra','-Werror',str(p/'test.c'),'-lpthread','-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
