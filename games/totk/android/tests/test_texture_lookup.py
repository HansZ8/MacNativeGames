"""Compile and execute the production registry lookup with a small fake registry."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
SOURCE=ROOT/'nx2android/nxnative/dm/android/gfx_vk_tex.c'
class Lookup(unittest.TestCase):
 def test_presence_missing_outputs_and_historical_version(self):
  source=SOURCE.read_text();start=source.index('int vk_tex_by_id(');end=source.index('\nstatic VkSamplerAddressMode',start);body=source[start:end]
  harness=r'''
#include <stdint.h>
#include <stddef.h>
#include <pthread.h>
#include <assert.h>
typedef struct {int identity;} tex_t;
typedef struct {int identity;} view_t;
typedef struct {int ok;tex_t t;int has_v;view_t v;uint64_t seq;} treg_ver;
typedef struct {treg_ver cur; treg_ver *old;} treg_t;
#define TREG_OLD 2
static treg_t g_treg[3];static int g_ntreg=3;
static pthread_mutex_t g_rmu=PTHREAD_MUTEX_INITIALIZER;
static __thread treg_ver t_treg;static uint64_t job;
uint64_t nvn_replaying_job(void){return job;}
'''+body+r'''
int main(void){
 const view_t *v=(void*)1;const tex_t *t=(void*)1;
 assert(vk_tex_by_id(0,&v,&t)==0 && !v && !t);
 g_treg[1].cur=(treg_ver){.ok=1,.t={42},.seq=20};
 assert(vk_tex_by_id(1,&v,&t)==1 && t && t->identity==42 && !v);
 treg_ver old[2]={{.ok=1,.t={17},.has_v=1,.v={8},.seq=10},{0}};
 g_treg[1].old=old;job=15;
 assert(vk_tex_by_id(1,&v,&t)==1 && t->identity==17 && v->identity==8);
 assert(vk_tex_by_id(3,&v,&t)==0 && !v && !t);
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(harness)
   subprocess.run(['clang','-Wall','-Wextra','-Werror',str(p/'test.c'),'-lpthread','-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
if __name__=='__main__':unittest.main()
