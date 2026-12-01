"""Run the actual Android foreground/background transition functions."""
from pathlib import Path
import subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[5]
class Lifecycle(unittest.TestCase):
 def test_resume_is_in_focus_and_duplicate_callbacks_are_idempotent(self):
  s=(ROOT/'nx2android/nxnative/dm/android/front_android.c').read_text();a=s.index('static void go_background(void)');b=s.index('static void on_pause(',a)
  code='''#include <stdatomic.h>
#include <assert.h>
static _Atomic int g_running,g_bg;
static int focus=1,suspended,holds,notifications;
void dm_focus_set(int s){focus=s;notifications++;}
void hold_sync(void){holds++;}
void dm_gfx_suspend(int s){suspended=s;}
'''+s[a:b]+'''
int main(void){
 go_background();assert(!suspended && !notifications);
 g_running=1;
 for(int i=0;i<3;i++){
  go_background();assert(focus==3 && suspended && g_bg);
  int n=notifications;go_background();assert(notifications==n);
  go_foreground();assert(focus==1 && !suspended && !g_bg);
  n=notifications;go_foreground();assert(notifications==n);
 }
 assert(holds==6 && notifications==6);return 0;
}
'''
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'test.c').write_text(code)
   subprocess.run(['clang','-std=c11','-Wall','-Wextra','-Werror',str(p/'test.c'),'-o',str(p/'test')],check=True)
   subprocess.run([str(p/'test')],check=True)
if __name__=='__main__':unittest.main()
