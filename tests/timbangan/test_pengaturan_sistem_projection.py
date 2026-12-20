"""Pure projection regression; not an auth/operator/database integration test."""
import ast
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("system_projection", ROOT / "app/timbangan/pengaturan/business/sistem.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class ProjectionTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse((ROOT / "app/timbangan/routes/master.py").read_text())
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_parameter_sesi")
        ns = {"tsettings": SimpleNamespace(secret_key="synthetic-secret-never-browser", sesi_hari=3)}
        exec(compile(ast.Module(body=[node], type_ignores=[]), "canonical_native_session_reader", "exec"), ns)
        self.session = ns["_parameter_sesi"]()
        self.version = dict(versi="115", komit="synthetic", revisi=None, head="private-schema-head", keadaan="tertinggal", unexposed="private")
        self.identity = [dict(nama="Nama perusahaan", nilai="Perusahaan Sintetis <uji>", env="Pengaturan PadiFlow → Data perusahaan", arti="Berlaku saat dokumen dibuat kembali.", extra="must stay server-side")]
    def project(self, **role):
        return module.proyeksi(self.identity, self.session, self.version, **role)
    def test_petugas_never_receives_admin_status_or_schema_head(self):
        p = self.project(admin=False, super_admin=False)
        self.assertIsNone(p["sesi"]); self.assertIsNone(p["skema"])
        self.assertNotIn("private-schema-head", json.dumps(p))
        self.assertNotIn("synthetic-secret-never-browser", json.dumps(p))
    def test_admin_uses_canonical_masked_native_reader(self):
        p = self.project(admin=True, super_admin=False)
        self.assertEqual(p["sesi"], self.session)
        self.assertEqual(p["sesi"][0]["nilai"], "sudah diset")
        self.assertNotIn("synthetic-secret-never-browser", json.dumps(p))
        self.assertFalse(p["boleh_ubah_operasional"])
    def test_super_badge_and_schema_status_preserved(self):
        p = self.project(admin=True, super_admin=True)
        self.assertTrue(p["boleh_ubah_operasional"])
        self.assertEqual(p["skema"], {k:self.version[k] for k in ("keadaan", "revisi", "head")})
    def test_extra_reader_fields_do_not_leak_or_mutate_inputs(self):
        before=json.dumps([self.identity,self.session,self.version],sort_keys=True)
        p=self.project(admin=True,super_admin=False)
        self.assertNotIn("extra",p["bukti"][0]);self.assertNotIn("unexposed",p["aplikasi"])
        self.assertEqual(p["bukti"][0]["nilai"],self.identity[0]["nilai"])
        self.assertEqual(before,json.dumps([self.identity,self.session,self.version],sort_keys=True))
    def test_empty_and_null_values_follow_native_string_projection(self):
        self.identity[0]["nilai"]=""
        self.assertEqual(self.project(admin=False,super_admin=False)["bukti"][0]["nilai"],"")
        self.identity[0]["nilai"]=None
        self.assertEqual(self.project(admin=False,super_admin=False)["bukti"][0]["nilai"],"None")

if __name__ == "__main__": unittest.main()
