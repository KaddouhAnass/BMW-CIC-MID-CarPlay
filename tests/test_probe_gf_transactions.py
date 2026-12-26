"""Public-only envelope tests; no original GF/FPGA binaries are necessary."""
import pathlib
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import probe_gf_transactions as p
import audit_mid_fpga_paths as a


class SyntheticElf:
    def __init__(self):
        self.data=bytes([0x5a])*p.RX_SIZE

    def offset(self,addr,size):
        if addr<0 or addr+size>len(self.data):
            raise ValueError("out of mapping")
        return addr


class TransactionProbeTests(unittest.TestCase):
    def test_unknown_library_refused_before_emulation(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/"unknown.so"
            f.write_bytes(b"not an approved sample")
            with self.assertRaisesRegex(ValueError,"fingerprint"):
                p.run(f,"/no/emulator")

    def test_scope_and_segment_permissions(self):
        f=p.Fixture(SyntheticElf(),"gf_surface_create")
        off,size=p.FUNCTIONS["gf_surface_create"]
        self.assertEqual(f.image[off:off+size],bytes([0x5a])*size)
        self.assertEqual(f.image[0x300:0x400],bytes(0x100))
        self.assertEqual(struct.unpack_from("<I",f.image,52+24)[0],5)
        self.assertEqual(struct.unpack_from("<I",f.image,84+24)[0],6)
        self.assertEqual(len(f.image),p.RX_SIZE+p.RW_SIZE)

    def test_executable_region_overlap_rejected(self):
        f=p.Fixture(SyntheticElf(),"gf_draw_finish")
        with self.assertRaisesRegex(ValueError,"overlapping"):
            f.reserve(0x100,8)

    def test_data_range_rejected(self):
        f=p.Fixture(SyntheticElf(),"gf_draw_finish")
        with self.assertRaisesRegex(ValueError,"data write"):
            f.words(p.DATA+p.RW_SIZE,[1])
        with self.assertRaisesRegex(ValueError,"data write"):
            f.words(p.DATA+1,[1])

    def test_duplicate_stub_and_bad_stack_rejected(self):
        f=p.Fixture(SyntheticElf(),"gf_draw_finish")
        f.stub("capture",0)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            f.stub("capture",0)
        with self.assertRaisesRegex(ValueError,"too many"):
            f.stub("huge",0,stack=10)

    def test_unverified_branch_rejected(self):
        with self.assertRaisesRegex(ValueError,"unknown relative call"):
            p.call_target(SyntheticElf(),0x1247a,"_gf_get_disp_format",p.FUNCTIONS["gf_surface_create"])

    def test_duplicate_sequence_is_not_silently_accepted(self):
        data=bytearray(p.RW_SIZE)
        p.patch32(data,p.SEQ-p.DATA,2)
        p.patch32(data,p.RECORDS-p.DATA,1)
        p.patch32(data,p.RECORDS+p.RECORD_SIZE-p.DATA,1)
        m=p.Memory(data,{"one":p.RECORDS,"two":p.RECORDS+p.RECORD_SIZE})
        with self.assertRaisesRegex(RuntimeError,"distinct ordered calls"):
            m.order()

    def test_record_counter_mismatch_rejected(self):
        data=bytearray(p.RW_SIZE)
        p.patch32(data,p.SEQ-p.DATA,2)
        p.patch32(data,p.RECORDS-p.DATA,1)
        m=p.Memory(data,{"one":p.RECORDS})
        with self.assertRaisesRegex(RuntimeError,"call counter"):
            m.order()

    def test_case_coverage(self):
        self.assertEqual(len(list(p.create_cases())),11)
        self.assertEqual(len(list(p.finish_cases())),6)
        self.assertEqual(len(list(p.layer_cases())),9)
        self.assertEqual(len(p.FORMAT_MAP),25)
        self.assertEqual(len(list(p.format_cases())),35)
        self.assertEqual(len(list(p.set_surfaces_cases())),5)
        self.assertEqual(len(list(p.update_cases())),4)


class StaticPathTests(unittest.TestCase):
    def test_invalid_elf_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/"unknown.so"
            f.write_bytes(b"not an ELF")
            with self.assertRaises(ValueError):
                a.checked_input(f,"fpga")

    def test_reviewed_site_count(self):
        self.assertEqual(len(a.GF_SITES),7)
        self.assertEqual(len(a.FPGA_SITES),9)


if __name__=="__main__":
    unittest.main()
