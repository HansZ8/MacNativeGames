"""Exercise production acquire handling before submission fence reset."""
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[5]
class Acquire(unittest.TestCase):
    def test_timeout_does_not_reset_or_submit(self):
        source = (ROOT/'nx2android/nxnative/dm/android/gfx_vk_present.c').read_text()
        begin = source.index('    uint32_t idx; VkResult r = vkAcquireNextImageKHR')
        end = source.index('    VkCommandBuffer cb = g_pcb[k];', begin)
        code = r"""
#include <stdint.h>
#include <assert.h>
#include <stdlib.h>
typedef int VkResult;
enum {VK_SUCCESS=0,VK_NOT_READY=1,VK_TIMEOUT=2,VK_SUBOPTIMAL_KHR=3,VK_ERROR_OUT_OF_DATE_KHR=-1,VK_NULL_HANDLE=0};
static struct {int dev;} V;
static int g_swap,g_acq[8],g_pfence[8],resets,rebuilds,next_result;
static unsigned g_nsimg=3;
#define VKLOG(...) ((void)0)
#define VKCHK(x) assert((x)==0)
#define die(...) abort()
static int vkAcquireNextImageKHR(int dev,int swap,uint64_t timeout,int sem,int fence,uint32_t *idx){(void)dev;(void)swap;(void)timeout;(void)sem;(void)fence;*idx=1;int r=next_result;next_result=VK_SUCCESS;return r;}
static int vkResetFences(int dev,int n,int *f){(void)dev;(void)n;(void)f;resets++;return 0;}
static void swap_destroy(void){rebuilds++;}
static int swap_make(void){return 1;}
static void acquire(void){unsigned k=0;
""" + source[begin:end] + r"""
}
int main(void){
 next_result=VK_TIMEOUT;acquire();assert(resets==0);
 next_result=VK_NOT_READY;acquire();assert(resets==0);
 next_result=VK_SUCCESS;acquire();assert(resets==1);
 next_result=VK_SUBOPTIMAL_KHR;acquire();assert(resets==2);
 next_result=VK_ERROR_OUT_OF_DATE_KHR;acquire();assert(resets==3 && rebuilds==1);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'test.c').write_text(code)
            subprocess.run(['clang','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True)
            subprocess.run([str(p/'test')],check=True)
