"""Exercise production input backing and buffer ownership/brightness submission."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
SOURCE=ROOT/'nx2android/nxnative/dm/android/front_android_surface.h'
class SurfaceInputHDR(unittest.TestCase):
 def test_backing_and_hdr_buffer_contract(self):
  s=SOURCE.read_text();a=s.index('static void present_layer_complete(');b=s.index('static ANativeWindow *present_layer_create(',a)
  code=r'''
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <stdatomic.h>
#include <pthread.h>
#define LOG(...) ((void)0)
#define AMEDIA_OK 0
#define ADATASPACE_SCRGB_LINEAR 1
#define ADATASPACE_BT2020_PQ 2
#define ADATASPACE_SRGB 3
#define ASURFACE_TRANSACTION_VISIBILITY_SHOW 1
#define WINDOW_FORMAT_RGBA_8888 1
typedef struct {int id;} AImage;
typedef int AImageReader;
typedef int AHardwareBuffer;
typedef int ASurfaceControl;
typedef int ASurfaceTransaction;
typedef int ASurfaceTransactionStats;
typedef int ANativeWindow;
typedef struct {int width,height,stride,format;void *bits;} ANativeWindow_Buffer;
struct point {float x,y;};
struct AHdrMetadata_smpte2086 {struct point displayPrimaryRed,displayPrimaryGreen,displayPrimaryBlue,whitePoint;float maxLuminance,minLuminance;};
struct AHdrMetadata_cta861_3 {float maxContentLightLevel,maxFrameAverageLightLevel;};
static pthread_mutex_t g_layer_mu=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t g_layer_done=PTHREAD_COND_INITIALIZER;
static ASurfaceControl layer;static ASurfaceControl *g_present_control=&layer;
static int g_layer_pending,g_layer_closing;static _Atomic int g_layer_mode;
static AImage *g_present_last,*next_image,*deleted;
static int acquire_result,buffer_result,delete_fence,space,commits,metadata,clears;
static float current_ratio,desired_ratio;
static AHardwareBuffer buffer;
static ASurfaceTransaction transaction;
static void *callback_context;
static void (*callback)(void *,ASurfaceTransactionStats *);
float vk_hdr_requested_headroom(void){return 16;}
float vk_hdr_white_nits(void){return 203;}
int AImageReader_acquireLatestImageAsync(AImageReader *r,AImage **out,int *fd){(void)r;*out=next_image;*fd=42;return acquire_result;}
int AImage_getHardwareBuffer(AImage *im,AHardwareBuffer **out){assert(im==next_image);*out=&buffer;return buffer_result;}
void AImage_deleteAsync(AImage *im,int fd){deleted=im;delete_fence=fd;}
int ASurfaceTransactionStats_getPreviousReleaseFenceFd(ASurfaceTransactionStats *st,ASurfaceControl *sc){(void)st;assert(sc==&layer);return 99;}
ASurfaceTransaction *ASurfaceTransaction_create(void){return &transaction;}
void ASurfaceTransaction_setBuffer(ASurfaceTransaction *t,ASurfaceControl *sc,AHardwareBuffer *b,int fd){assert(t==&transaction && sc==&layer && b==&buffer && fd==42);}
void ASurfaceTransaction_setBufferDataSpace(ASurfaceTransaction *t,ASurfaceControl *sc,int value){assert(t==&transaction && sc==&layer);space=value;}
static void extended(ASurfaceTransaction *t,ASurfaceControl *sc,float current,float desired){assert(t==&transaction && sc==&layer);current_ratio=current;desired_ratio=desired;}
static void headroom(ASurfaceTransaction *t,ASurfaceControl *sc,float desired){assert(t==&transaction && sc==&layer);assert(desired==desired_ratio);}
static void (*g_layer_extended)(ASurfaceTransaction *,ASurfaceControl *,float,float)=extended;
static void (*g_layer_headroom)(ASurfaceTransaction *,ASurfaceControl *,float)=headroom;
void ASurfaceTransaction_setHdrMetadata_smpte2086(ASurfaceTransaction *t,ASurfaceControl *sc,struct AHdrMetadata_smpte2086 *m){assert(t==&transaction && sc==&layer);if(!m){clears++;return;}assert(m->maxLuminance==3248);metadata++;}
void ASurfaceTransaction_setHdrMetadata_cta861_3(ASurfaceTransaction *t,ASurfaceControl *sc,struct AHdrMetadata_cta861_3 *m){assert(t==&transaction && sc==&layer);if(!m){clears++;return;}assert(m->maxContentLightLevel==3248 && m->maxFrameAverageLightLevel==0);metadata++;}
void ASurfaceTransaction_setVisibility(ASurfaceTransaction *t,ASurfaceControl *sc,int v){assert(t==&transaction && sc==&layer && v==1);}
void ASurfaceTransaction_setZOrder(ASurfaceTransaction *t,ASurfaceControl *sc,int v){assert(t==&transaction && sc==&layer && v==1);}
void ASurfaceTransaction_setOnComplete(ASurfaceTransaction *t,void *ctx,void (*fn)(void *,ASurfaceTransactionStats *)){assert(t==&transaction);callback=fn;callback_context=ctx;}
void ASurfaceTransaction_apply(ASurfaceTransaction *t){assert(t==&transaction);commits++;}
void ASurfaceTransaction_delete(ASurfaceTransaction *t){assert(t==&transaction);}
static unsigned char pixels[4*8*3];static int lock_result,posted;
int ANativeWindow_setBuffersGeometry(ANativeWindow *w,int x,int y,int f){(void)w;assert(x==0 && y==0 && f==WINDOW_FORMAT_RGBA_8888);return 0;}
int ANativeWindow_lock(ANativeWindow *w,ANativeWindow_Buffer *b,void *r){(void)w;(void)r;*b=(ANativeWindow_Buffer){5,3,8,1,pixels};return lock_result;}
int ANativeWindow_unlockAndPost(ANativeWindow *w){(void)w;posted++;return 0;}
'''+s[a:b]+r'''
int main(void){
 memset(pixels,255,sizeof pixels);assert(!present_layer_backing(NULL));assert(posted==1);
 for(unsigned i=0;i<sizeof pixels;i++)assert(!pixels[i]);
 lock_result=-1;assert(present_layer_backing(NULL)==-1 && posted==1);
 AImage images[4]={{1},{2},{3},{4}};
 g_layer_mode=2;next_image=&images[0];present_layer_image(NULL,NULL);
 assert(space==ADATASPACE_SCRGB_LINEAR && current_ratio==1 && desired_ratio==16);
 assert(g_present_last==&images[0] && !deleted && !callback_context && g_layer_pending==1);
 callback(callback_context,NULL);assert(g_layer_pending==0 && !deleted);
 next_image=&images[1];present_layer_image(NULL,NULL);
 assert(callback_context==&images[0] && !deleted);
 callback(callback_context,NULL);assert(deleted==&images[0] && delete_fence==99);
 g_layer_mode=0;next_image=&images[2];present_layer_image(NULL,NULL);
 assert(space==ADATASPACE_SRGB && current_ratio==1 && desired_ratio==1 && clears==6);
 callback(callback_context,NULL);
 g_layer_mode=1;next_image=&images[3];present_layer_image(NULL,NULL);
 assert(space==ADATASPACE_BT2020_PQ && metadata==2 && current_ratio==1 && desired_ratio==16);
 callback(callback_context,NULL);
 int n=commits;acquire_result=-1;present_layer_image(NULL,NULL);assert(commits==n);
 acquire_result=0;buffer_result=-1;present_layer_image(NULL,NULL);assert(commits==n && deleted==next_image && delete_fence==42);
 g_layer_closing=1;present_layer_image(NULL,NULL);assert(commits==n);
 return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-std=gnu11','-Wall','-Wextra','-Werror','-fsanitize=undefined',str(p/'test.c'),'-pthread','-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True,timeout=10)
if __name__=='__main__':unittest.main()
