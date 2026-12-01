"""Exercise production deferred-update hazard selection, not a duplicate policy."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
class StorageOrder(unittest.TestCase):
 def test_storage_read_lands_overlapping_updates_but_cbuf_keeps_shadow(self):
  s=(ROOT/'nx2android/nxnative/dm/android/gfx_vk_exec.c').read_text();a=s.index('static int land_buffer_updates(');b=s.index('static int prepare_draw(',a)
  code=r'''
#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#define VKLOG(...) ((void)0)
enum {RK_CBUF,RK_UBO_PTR,RK_SBUF,RK_SBUF_UBO};
typedef struct {int kind,reg,off;} dmsv_bind;
typedef struct {int nbind;dmsv_bind *b;} vkshader_t;
typedef struct {uint64_t hi;} vkpool_t;
typedef struct {uint64_t addr,size;} range;
static struct {vkshader_t *sh[3];range ubo[3][16],ssbo[3][16];} S;
static vkpool_t pool={0x10000};static int pending,landed;
int vk_ubd_pending(void){return pending;}
int vk_ubd_overlaps(uint64_t a,uint64_t n){return pending && a<0x2020 && a+n>0x2010;}
static vkpool_t *vk_pool_of(uint64_t a,uint64_t n){return a>=0x1000 && a+n<=pool.hi?&pool:NULL;}
static uint32_t ubo_word(int st,int reg,int off){(void)st;(void)reg;return off==0?0x2000:0;}
static void vk_end_pass_land(void){landed++;pending=0;}
'''+s[a:b]+r'''
int main(void){
 dmsv_bind bind={RK_CBUF,0,0};vkshader_t shader={1,&bind};S.sh[0]=&shader;
 S.ubo[0][0]=(range){0x2000,0x100};S.ssbo[0][0]=S.ubo[0][0];pending=1;
 land_storage_updates();assert(landed==0 && pending);
 bind.kind=RK_UBO_PTR;land_storage_updates();assert(landed==1 && !pending);
 pending=1;S.ubo[0][0].addr=0x3000;land_storage_updates();assert(landed==1 && pending);
 bind.kind=RK_SBUF;land_storage_updates();assert(landed==2 && !pending);
 pending=1;bind.kind=RK_SBUF_UBO;land_storage_updates();assert(landed==3 && !pending);
 land_storage_updates();assert(landed==3);
 pending=1;assert(!land_buffer_updates(0x3000,16));assert(landed==3);
 assert(land_buffer_updates(0x2000,32));assert(landed==4 && !pending);
 pending=1;assert(!land_buffer_updates(0,32));assert(pending);
 assert(land_buffer_updates(0x2000,0));assert(landed==5 && !pending);return 0;
}
'''
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp);(p/'test.c').write_text(code);subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True);subprocess.run([str(p/'test')],check=True)
if __name__=='__main__':unittest.main()
