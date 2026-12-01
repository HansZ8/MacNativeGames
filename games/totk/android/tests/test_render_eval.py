from pathlib import Path
import importlib.util,struct,tempfile,unittest
spec=importlib.util.spec_from_file_location('render_eval',Path(__file__).resolve().parents[1]/'tools/render_eval.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Capture(unittest.TestCase):
 def test_float_statistics_keep_hdr_and_exclude_alpha(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'raw';p.write_bytes(struct.pack('<4e',.25,2,8,1))
   stats=m.raw_stats(p,97)
   self.assertEqual(stats['finite_channels'],3)
   self.assertEqual(stats['channels_above_one'],2)
   self.assertEqual(stats['maximum'],8)
   p.write_bytes(struct.pack('<I',(15<<6)|((16<<6)<<11)|((17<<5)<<22)))
   stats=m.raw_stats(p,122)
   self.assertEqual(stats['minimum'],1);self.assertEqual(stats['maximum'],4)
 def test_requires_written_image_record_and_preserves_subresource_identity(self):
  text="pass dump 00 is the submission's pass -100 attachment 0 (present 42)\n"
  self.assertEqual(m.manifest(text),[])
  text+='pass dump 00: 2x1 format 97 → /device/pass_00.ppm\n'
  self.assertEqual(m.manifest(text)[0]['pass'],-100)
  self.assertEqual(m.manifest(text)[0]['present'],42)
 def test_rejects_partial_transfer_and_checks_pixels(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'a.ppm';p.write_bytes(b'P6\n2 1\n255\n'+bytes([0,0,0,255,255]))
   with self.assertRaises(ValueError):m.ppm_stats(p)
   p.write_bytes(p.read_bytes()+b'\xff');s=m.ppm_stats(p)
   self.assertEqual(s['zero_channel_fraction'],.5)
   self.assertEqual(s['mean_encoded_channel'],127.5)
if __name__=='__main__':unittest.main()
