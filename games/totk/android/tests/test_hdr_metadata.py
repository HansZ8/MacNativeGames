"""Exercise the actual Vulkan metadata publisher with a capturing dispatch."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
SOURCE=ROOT/'nx2android/nxnative/dm/android/gfx_vk_present.c'
class Metadata(unittest.TestCase):
 def test_peak_updates_reach_compositor_without_invented_frame_average(self):
  s=SOURCE.read_text();a=s.index('static void hdr_metadata_update(void)');b=s.index('static void present_window(',a)
  code=r'''
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#include <math.h>
#include <string.h>
#define VK_STRUCTURE_TYPE_HDR_METADATA_EXT 1000105000
#define VKLOG(...) ((void)0)
typedef struct {float x,y;} VkXYColorEXT;
typedef struct {int sType;const void *pNext;VkXYColorEXT displayPrimaryRed,displayPrimaryGreen,displayPrimaryBlue,whitePoint;float maxLuminance,minLuminance,maxContentLightLevel,maxFrameAverageLightLevel;} VkHdrMetadataEXT;
static struct {int has_hdr_metadata;void *dev;} V;
static void *g_swap;static int g_swap_hdr;static float g_metadata_peak,peak=1624;
float vk_hdr_white_nits(void){return 203;}
float vk_hdr_requested_headroom(void){return peak/203.f;}
static VkHdrMetadataEXT captured;static unsigned calls;
static void capture(void *device,uint32_t count,void *const *swaps,const VkHdrMetadataEXT *m){(void)device;assert(count==1 && swaps==&g_swap);captured=*m;calls++;}
static void (*vkSetHdrMetadataEXT)(void *,uint32_t,void *const *,const VkHdrMetadataEXT *)=capture;
'''+s[a:b]+r'''
int main(void){
 hdr_metadata_update();assert(calls==0);
 V.has_hdr_metadata=1;hdr_metadata_update();assert(calls==0);
 g_swap_hdr=1;hdr_metadata_update();assert(calls==1);
 assert(captured.sType==VK_STRUCTURE_TYPE_HDR_METADATA_EXT && captured.pNext==NULL);
 assert(captured.maxLuminance==1624 && captured.maxContentLightLevel==1624);
 assert(captured.maxFrameAverageLightLevel==0 && captured.minLuminance==0);
 assert(fabsf(captured.whitePoint.x-.3127f)<1e-7f);
 hdr_metadata_update();assert(calls==1);
 peak=406;hdr_metadata_update();assert(calls==2 && captured.maxContentLightLevel==406);
 g_metadata_peak=0;hdr_metadata_update();assert(calls==3);
 vkSetHdrMetadataEXT=NULL;peak=812;hdr_metadata_update();assert(calls==3);
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(p/'test.c'),'-lm','-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True,timeout=10)
if __name__=='__main__':unittest.main()
