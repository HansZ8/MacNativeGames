"""Replay the TOTK clear lifecycle against the production NVN adapter."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
BACKEND=ROOT/'nx2android/nxnative/dm/android'
class ConditionalRender(unittest.TestCase):
 def test_clear_once_timestamp_record_and_unknown_occlusion(self):
  source=r'''
#include <assert.h>
#include "gfx_vk_conditional.h"
int main(void){
 dm_vk_conditional s={0};uint64_t rec[4]={1,0,0,0};uint64_t a=(uint64_t)(uintptr_t)rec;
 dm_rc_reset(&s);
 assert(!dm_rc_set(&s,1,a)); // CPU requests the first clear (1 != 0).
 dm_rc_report(&s,a,0x10); // GPU timestamp report: counter=0, second word=time.
 assert(dm_rc_set(&s,1,a)); // Same submission must preserve the first lighting round.
 assert(!dm_rc_set(&s,2,0)); // SetRenderEnable(true) restores all ordinary draws.
 rec[0]=0;rec[1]=123456789;dm_rc_reset(&s);
 assert(dm_rc_set(&s,1,a)); // Completed timestamp: compare counter, not timestamp.
 assert(!dm_rc_set(&s,0,a));
 rec[0]=1;assert(!dm_rc_set(&s,1,a)); // Next frame may explicitly request another clear.
 dm_rc_report(&s,a,1);assert(!dm_rc_set(&s,1,a)); // Unknown occlusion may not discard content.
 dm_rc_reset(&s);rec[0]=0;assert(!dm_rc_set(&s,1,a));
 assert(dm_rc_set(&s,3,0));assert(!dm_rc_set(&s,2,0));
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(source)
   subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined','-I',str(BACKEND),str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True,timeout=10)
if __name__=='__main__':unittest.main()
