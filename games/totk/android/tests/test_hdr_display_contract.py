"""Keep the Mac relative-SDR-white uniform contract across Android display modes."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
SOURCE=ROOT/'nx2android/nxnative/dm/android/totk_hdr.c'
REFERENCE=ROOT/'MacNativeGames/games/totk/third_party/d2r_gfx/gfx/nvn/totk_hdr.h'
class DisplayContract(unittest.TestCase):
 def test_pq_content_range_keeps_mac_grading_without_display_feedback(self):
  source=SOURCE.read_text().replace('#include "gfx_vk.h"','').replace('#include "totk_hdr.h"','')
  code=r'''
#include <stdint.h>
#include <stdatomic.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#define TOTK_HDR_FRONTEND 1
'''+f'#include "{REFERENCE}"\n'+r'''
static int window_changes;
void dm_hdr_window_changed(void){window_changes++;}
const char *dm_main_build(void){return "277178b7dba1b6d4949a84778d4abc58";}
'''+source+r'''
int main(void){
 setenv("TOTK_HDR","1",1);vk_hdr_surface(1);vk_hdr_begin_frame();vk_hdr_display_peak(3200);
 assert(vk_hdr_white_nits()==203);
 assert(vk_hdr_peak_nits()==1000);
 assert(fabsf(vk_hdr_requested_headroom()-1000.f/203.f)<1e-6f);
 setenv("TOTK_HDR_PEAK_NITS","3200",1);
 const float h[]={1,1.5,2,3,5,8,16};
 for(unsigned k=0;k<sizeof h/sizeof *h;k++){
  vk_hdr_display_headroom(h[k]);float v[16];vk_hdr_uniform(v,1);
  TotkHDRUniform ref;float peak=3200.f/203.f;
  totk_hdr_uniform_snapshot(&ref,peak,1);
  for(int i=0;i<16;i++)assert(fabsf(v[i]-ref.v[i])<1e-6f);
  assert(fabsf(vk_hdr_requested_headroom()-3200.f/203.f)<1e-6f);
  assert(vk_hdr_white_nits()==203); // HDR peak changes may not pull down diffuse/UI white.
  assert(vk_hdr_peak_nits()==3200); // A granted ratio of 1 must not erase the requested highlights.
 }
 vk_hdr_display_headroom(8);setenv("TOTK_HDR_PEAK_NITS","10000",1);
 assert(vk_hdr_peak_nits()==3200); // The content cap remains bounded by the advertised panel peak.
 setenv("DM_HDR_FOLLOW_HEADROOM","1",1);assert(vk_hdr_peak_nits()==1624);
 unsetenv("DM_HDR_FOLLOW_HEADROOM");
 setenv("TOTK_HDR_PEAK_NITS","1000",1);assert(vk_hdr_peak_nits()==1000);
 vk_hdr_display_headroom(NAN);assert(vk_hdr_peak_nits()==1000);
 // Relative-white output follows granted headroom; its request never ratchets down.
 unsetenv("TOTK_HDR_PEAK_NITS");vk_hdr_surface(2);
 const float granted[]={1,2,4,8,1,3};
 for(unsigned i=0;i<sizeof granted/sizeof *granted;i++){
  vk_hdr_display_headroom(granted[i]);
  assert(fabsf(vk_hdr_peak_nits()-fminf(1000,203*granted[i]))<1e-4f);
  assert(fabsf(vk_hdr_requested_headroom()-1000.f/203.f)<1e-6f);
  float mapped[16];vk_hdr_uniform(mapped,1);TotkHDRUniform ref;
  totk_hdr_uniform_snapshot(&ref,fminf(granted[i],1000.f/203.f),1);
  for(int k=0;k<16;k++)assert(fabsf(mapped[k]-ref.v[k])<1e-6f);
 }
 setenv("TOTK_HDR_HEADROOM","2",1);vk_hdr_display_headroom(8);
 assert(vk_hdr_requested_headroom()==2 && vk_hdr_peak_nits()==406);
 vk_hdr_display_headroom(1);assert(vk_hdr_peak_nits()==203 && vk_hdr_requested_headroom()==2);
 unsetenv("TOTK_HDR_HEADROOM");
 vk_hdr_set_user(0);vk_hdr_begin_frame();float v[16];vk_hdr_uniform(v,1);assert(v[0]==0);
 assert(!vk_hdr_requested() && window_changes==1);
 vk_hdr_set_user(1);assert(vk_hdr_requested() && window_changes==2);
 setenv("TOTK_HDR","0",1);assert(!vk_hdr_requested());
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(p/'test.c'),'-lm','-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True,timeout=10)
if __name__=='__main__':unittest.main()
