"""Public-only probe-envelope regression; no proprietary input."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import probe_gf_layer_contract as p
import probe_gf_transactions as old


class SyntheticElf:
    def __init__(self):
        self.data=bytes([0x5a])*old.RX_SIZE

    def offset(self,addr,size):
        if addr<0 or addr+size>len(self.data):
            raise ValueError("out of mapping")
        return addr


class LayerContractEnvelope(unittest.TestCase):
    def test_unknown_reference_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"bad"
            f.write_bytes(b"not a reference")
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                p.run(f,"/no/qemu")

    def test_case_counts_and_unique_names(self):
        a=list(p.create_cases());q=list(p.query_cases())
        self.assertEqual(len(a),15)
        self.assertEqual(len(q),10)
        self.assertEqual(len({c["name"] for c in a}),len(a))
        self.assertEqual(len({c[0] for c in q}),len(q))

    def test_output_spans(self):
        self.assertEqual([d for _,d in p.MAPPING],
                         [0]+list(range(16,64,4))+list(range(80,96,4)))
        self.assertEqual(set(p.GROUPS),{1,8,16,32,64})

    def test_extent_not_global(self):
        f=p.LayerFixture(SyntheticElf(),"gf_surface_create_layer")
        off,size=p.EXTENTS["gf_surface_create_layer"]
        self.assertEqual(f.extent,(off,size))
        self.assertEqual(f.image[off:off+size],bytes([0x5a])*size)
        self.assertNotIn("gf_surface_create_layer",old.FUNCTIONS)
        self.assertEqual(f.image[0x300:0x400],bytes(0x100))

    def test_special_shim_isolated_and_nonduplicated(self):
        f=p.LayerFixture(SyntheticElf(),"gf_layer_query_state")
        ptr=f.special_stub("query",0,"reply")
        self.assertEqual(ptr,old.BASE+0x400)
        self.assertEqual(f.image[0x500:0x600],bytes(0x100))
        with self.assertRaises(ValueError):
            f.special_stub("query",0,"reply")
        with self.assertRaises(ValueError):
            f.special_stub("bad",0,"bad-operation")

    def test_array_shim_and_entry_fit(self):
        f=p.LayerFixture(SyntheticElf(),"gf_surface_create_layer")
        f.special_stub("allocation",0,"arrays")
        f.entry([p.OUT,p.LAYER_LIST,17,0x42],[800,480,0x1510,p.PALETTE,0])
        self.assertEqual(f.image[0x300:0x400],bytes(0x100))
        self.assertEqual(f.image[0x500:0x600],bytes(0x100))


if __name__=="__main__":
    unittest.main()
