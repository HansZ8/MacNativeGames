"""Execute the transferred ARM64 stubs, including register/stack preservation."""
import importlib.util
import os
import struct
import sys
import unittest
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_SP, UC_ARM64_REG_X16, UC_ARM64_REG_X17, UC_ARM64_REG_S0, UC_ARM64_REG_NZCV
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
# The instruction encoders are supplied by the pinned Android dependency.
NX=ROOT.parents[3]/'nx2android/nxnative/dm/tools'
sys.path.insert(0,str(NX))
import mobile_patch

class Context:
    def __init__(self): self.pc=0x700000; self.code={}; self.sites=[]; self.patches={}
    def here(self): return self.pc
    def emit(self,w): self.code[self.pc]=w; self.pc+=4
    def site(self,off,expected): self.sites.append((off,expected))
    def put(self,off,words,reason): self.patches[off]=words

class MobilePatchTests(unittest.TestCase):
    def run_stub(self,ctx,site):
        uc=Uc(UC_ARCH_ARM64,UC_MODE_ARM)
        for page in {site&~4095,0x800000,*[addr&~4095 for addr in ctx.code]}:
            uc.mem_map(page,4096)
        for addr,w in ctx.code.items(): uc.mem_write(addr,struct.pack('<I',w))
        uc.mem_write(site,struct.pack('<I',ctx.patches[site][0]))
        uc.reg_write(UC_ARM64_REG_SP,0x800800)
        uc.reg_write(UC_ARM64_REG_X16,0x1122334455667788); uc.reg_write(UC_ARM64_REG_X17,0xaabbccddeeff0011)
        uc.reg_write(UC_ARM64_REG_NZCV,0xa0000000)
        uc.emu_start(site,site+4,count=20)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_SP),0x800800)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_X16),0x1122334455667788)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_X17),0xaabbccddeeff0011)
        self.assertEqual(uc.reg_read(UC_ARM64_REG_NZCV),0xa0000000)
        return struct.unpack('<f',struct.pack('<I',uc.reg_read(UC_ARM64_REG_S0)))[0]
    def test_handheld_dimensions_after_canvas_scaling(self):
        c=Context(); mobile_patch.emit_render_size(c)
        self.assertEqual(self.run_stub(c,0x585e48)*1280/1920,960)
        self.assertEqual(self.run_stub(c,0x585e54)*1280/1920,540)
        self.assertEqual(c.sites,[(0x585e48,'6001221e'),(0x585e54,'4001221e')])
    def test_fractional_base_dimensions(self):
        c=Context(); mobile_patch.emit_render_size(c,961,541)
        self.assertEqual(self.run_stub(c,0x585e48)*1280/1920,961)
        self.assertEqual(self.run_stub(c,0x585e54)*1280/1920,541)
    def test_reject_unverified_canvas(self):
        with self.assertRaises(ValueError): mobile_patch.emit_render_size(Context(),canvas_width=1920)
    def test_reject_bad_dimensions(self):
        for w,h in ((0,540),(960,0),(4097,540),(960,4097)):
            with self.assertRaises(ValueError): mobile_patch.emit_render_size(Context(),w,h)
    @unittest.skipUnless(os.environ.get('TOTK_REWRITTEN_MAIN'), 'requires private rewritten game image')
    def test_actual_rewritten_main(self):
        path=Path(os.environ['TOTK_REWRITTEN_MAIN'])
        cuts=path.with_name('main.cuts.tsv').read_text()
        self.assertIn(mobile_patch.BUILD_ID,cuts)
        image=path.read_bytes()
        for site,expected in ((0x585e48,960),(0x585e54,540)):
            self.assertIn(f'{site:#x}\t',cuts)
            word=struct.unpack_from('<I',image,site)[0]
            self.assertEqual(word>>26,5)  # B imm26
            imm=word&0x3ffffff
            if imm&(1<<25): imm-=1<<26
            target=site+imm*4
            self.assertGreaterEqual(target,0)
            self.assertLessEqual(target+24,len(image))
            c=Context(); c.patches[site]=[word]
            c.code={target+i:struct.unpack_from('<I',image,target+i)[0] for i in range(0,24,4)}
            self.assertEqual(self.run_stub(c,site)*1280/1920,expected)

if __name__=='__main__': unittest.main()
