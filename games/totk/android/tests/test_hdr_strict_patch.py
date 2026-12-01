"""Preserve authenticated HDR anchors across strict SPIRV-Cross temporary forms."""
import importlib.util
from pathlib import Path
import sys
import unittest
TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
spec = importlib.util.spec_from_file_location('hdr_strict_test_patch', TOOLS / 'patch_hdr_spirv.py')
patch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(patch)
sys.path.pop(0)

class StrictHDR(unittest.TestCase):
    def compose(self, strict):
        lines = ['void main() {', 'fp_c1._m0[0].z;', 'fp_c3._m0[0].y;']
        for target, ch, temp in [('_51','x','_110'),('_53','y','_116'),('_55','z','_122')]:
            expr=f'min(_47.{ch}, 10000.0) + _49.{ch}'
            if strict:
                lines += [f'    precise float {temp} = {expr};',f'    float {target} = {temp};']
            else:
                lines += [f'    float {target} = {expr};']
        return '\n'.join(lines+['    _34.w = 0.0;', '}'])

    def test_compose_accepts_both_verified_shapes(self):
        for strict in (False, True):
            out=patch.patch_glsl('0ac9a54938974396',self.compose(strict))
            self.assertIn('_34.xyz=hdr_scene_map',out)
            if strict:
                self.assertIn('precise float _110',out)

    def test_compose_rejects_changed_math_or_alias(self):
        for changed in (self.compose(True).replace('10000.0','9999.0'),
                        self.compose(True).replace('float _51 = _110','float _51 = _116')):
            with self.assertRaises(ValueError):
                patch.patch_glsl('0ac9a54938974396',changed)

    def test_strict_post_preserves_precise_boundary(self):
        source='void main() {\n'+ '\n'.join(
            f'    precise float _{100+i} = clamp(value_{ch}, 0.0, 1.0) * 3.5;\n    _32.{ch} = _{100+i};'
            for i,ch in enumerate('xyz'))+'\n}'
        out=patch.patch_glsl('ac58fc18eda5f387',source)
        for ch in 'xyz':
            self.assertIn(f'precise float hdrPost_{ch} = value_{ch};',out)
        with self.assertRaises(ValueError):
            patch.patch_glsl('ac58fc18eda5f387',source.replace('_32.y = _101','_32.y = _100'))
