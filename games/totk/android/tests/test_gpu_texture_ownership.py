"""Exercise production GPU-write publication and CPU ownership transitions."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[5]
SOURCE = ROOT / 'nx2android/nxnative/dm/android/gfx_vk_tex.c'

class Ownership(unittest.TestCase):
    def test_gpu_write_survives_first_use_poll_and_explicit_cpu_write_reclaims(self):
        source = SOURCE.read_text()
        begin = source.index('void mtl_tex_cpu_written(')
        end = source.index('// Linear textures', begin)
        harness = r'''
#include <stdint.h>
#include <assert.h>
#include <stddef.h>
#include <pthread.h>
typedef struct { uint64_t serial; int has_layout; } tex_t;
typedef struct { uint64_t wseq, rseen; int gpu_w; } vkimg_t;
typedef struct { void *entries[8]; } nvn_hmap;
static nvn_hmap g_cpu_written, g_gpu_written;
static uint64_t g_wseq, g_tex_gen;
static pthread_mutex_t g_cw_mu = PTHREAD_MUTEX_INITIALIZER;
static void *nvn_hm_get(nvn_hmap *m, const uint64_t *k) { return m->entries[*k]; }
static void nvn_hm_put(nvn_hmap *m, const uint64_t *k, void *v) { m->entries[*k]=v; }
static void nvn_hm_del(nvn_hmap *m, const uint64_t *k) { m->entries[*k]=0; }
''' + source[source.index('static void image_cpu_replaced('):source.index('static void pkg_upload(vkimg_t')] + source[begin:end] + source[source.index('void mtl_tex_init('):source.index('void mtl_tex_release(')] + r'''
int main(void) {
 tex_t a={.serial=1}, b={.serial=2}; vkimg_t image={0};
 mtl_tex_cpu_written(&a); assert(g_cpu_written.entries[1]);
 vk_tex_mark_written(&image,&a);
 assert(image.gpu_w && image.wseq==1 && g_gpu_written.entries[1]);
 assert(pkg_gpu_authoritative(&image,&a));
 vkimg_t fresh={0}; assert(!pkg_gpu_authoritative(&fresh,&a));
 /* Polling must now skip stale CPU bytes, even if its pages are dirty. */
 if (!nvn_hm_get(&g_gpu_written,&a.serial)) assert(!"stale CPU upload");
 vk_tex_mark_written(&image,&b);
 assert(image.wseq==2 && g_gpu_written.entries[2]);
 mtl_tex_cpu_written(&a);
 assert(!g_gpu_written.entries[1] && g_gpu_written.entries[2]);
 assert(!pkg_gpu_authoritative(&image,&a));
 assert(pkg_gpu_authoritative(&image,&b));
 /* Finalize retires the object, not an already recorded image reference. */
 nvn_hm_del(&g_cpu_written,&b.serial);nvn_hm_del(&g_gpu_written,&b.serial);
 assert(pkg_gpu_authoritative(&image,&b));
 mtl_tex_cpu_written(&b);assert(!pkg_gpu_authoritative(&image,&b));
 tex_t replacement={.serial=3,.has_layout=1};
 mtl_tex_init(&replacement);assert(!pkg_gpu_authoritative(&image,&replacement));
 vk_tex_mark_written(&image,&replacement);assert(pkg_gpu_authoritative(&image,&replacement));
 vk_tex_mark_written(NULL,&a); assert(g_wseq==3);
 /* CPU replacement must survive object finalization without reviving the
    retired GPU writer, including when the image storage key is reused. */
 mtl_tex_cpu_written(&replacement);
 image.rseen=9;
 image_cpu_replaced(&image);
 nvn_hm_del(&g_cpu_written,&replacement.serial);
 nvn_hm_del(&g_gpu_written,&replacement.serial);
 assert(!pkg_gpu_authoritative(&image,&replacement));
 assert(!image.wseq && !image.rseen);
 vk_tex_mark_written(&image,&replacement);
 assert(pkg_gpu_authoritative(&image,&replacement) && image.wseq==4);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/'test.c').write_text(harness)
            subprocess.run(['clang','-Wall','-Wextra','-Werror',str(p/'test.c'),'-lpthread','-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)

if __name__ == '__main__':
    unittest.main()
