"""Check translator access metadata and conservative legacy handling."""
import ast
import re
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[5]
SOURCE = ROOT / 'nx2android/nxnative/dm/android/tools/shader_vk.py'
class ImageAccess(unittest.TestCase):
    def test_access_metadata_is_bound_to_matching_descriptor(self):
        tree = ast.parse(SOURCE.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'classify')
        scope = {'re': re, 'IMG_BASE': 0x120, 'IMG_SLOTS': 8}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SOURCE), 'exec'), scope)
        binding = {'name': 'cs_i2d_tcb_48', 'type': 'storage', 'binding': 6}
        classify = scope['classify']
        for flags, readonly in [(2, True), (7, False)]:
            result = classify('cs', binding, {'images': [{'binding': 6, 'flags': flags}]})
            self.assertEqual(result['readonly'], readonly)
            self.assertEqual(result['rw'], not readonly)
        for res in ({}, {'images': [{'binding': 5, 'flags': 2}]}):
            self.assertNotIn('readonly', classify('cs', binding, res))

    def test_storage_buffer_write_flag(self):
        tree = ast.parse(SOURCE.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'classify')
        scope = {'re': re, 'SSBO': {'ps': 0x510}}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), str(SOURCE), 'exec'), scope)
        binding = {'name': 'fp_s0', 'type': 'ssbo', 'binding': 8}
        for flags, expected in [(0, False), (1, True)]:
            res = {'sbufs': [{'binding': 8, 'cb_slot': 0, 'cb_offset': 0x550//4, 'flags': flags}]}
            result = scope['classify']('ps', binding, res)
            self.assertEqual(result['rw'], expected)
            self.assertEqual(result['reg'], 4)
