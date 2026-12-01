"""Validate the generic ADB sequence, timing and failure behavior without a phone."""
from pathlib import Path
import importlib.util,subprocess,tempfile,unittest,json
P=Path(__file__).resolve().parents[1]/'tools/launch_save.py'
spec=importlib.util.spec_from_file_location('launch_save',P);launch=importlib.util.module_from_spec(spec);spec.loader.exec_module(launch)
class LaunchSave(unittest.TestCase):
 def test_save_selection_precedes_second_confirmation(self):
  keys=[]
  def run(args,**kwargs):
   if 'keyevent' in args:keys.append(args[-1])
   return subprocess.CompletedProcess(args,0,'device\n','')
  self.assertEqual(launch.main(['--save-index','5'],run=run,sleep=lambda _:None),0)
  self.assertEqual(keys,['97']+['20']*5+['97','97'])
 def test_three_delayed_confirmations_and_report(self):
  commands=[];waits=[]
  def run(args,**kwargs):
   commands.append(args);return subprocess.CompletedProcess(args,0,'device\n' if args[-1]=='get-state' else '', '')
  with tempfile.TemporaryDirectory() as d:
   report=Path(d)/'report.json'
   self.assertEqual(launch.main(['--serial','test-phone','--report',str(report)],run=run,sleep=waits.append,monotonic=lambda:0),0)
   self.assertEqual(waits,[30,2,2,30])
   self.assertEqual([x[-5:] for x in commands[3:]],[['input','gamepad','keyevent','--longpress','97']]*3)
   self.assertIn('force-stop',commands[1]);self.assertIn('start',commands[2])
   self.assertEqual(json.loads(report.read_text())['status'],'input-sequence-completed')
 def test_failed_key_stops_remaining_keys(self):
  keys=[]
  def run(args,**kwargs):
   if 'keyevent' in args:
    keys.append(args)
    if len(keys)==2:raise subprocess.CalledProcessError(1,args,stderr='device disconnected')
   return subprocess.CompletedProcess(args,0,'device\n','')
  self.assertEqual(launch.main(['--no-launch','--boot-delay','0','--press-delay','0','--load-delay','0'],run=run,sleep=lambda _:None),1)
  self.assertEqual(len(keys),2)
if __name__=='__main__':unittest.main()
