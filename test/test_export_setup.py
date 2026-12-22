import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "setup"))
from catalog_host import handle, read_json, serve
from catalog_setup import DemoRegistry, Helper


class SharedExportTests(unittest.TestCase):
    def test_only_a_successful_export_replaces_previous(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(handle({"action": "ping"}, folder)["protocol"], 1)
            self.assertFalse((folder / "export.json").exists())
            self.assertEqual(handle({"action": "stage", "ids": [21, 21, 34], "filters": {}}, folder)["count"], 2)
            first = read_json(folder / "export.json")
            self.assertEqual(first["ids"], [21, 34])
            for invalid in ([], [False], [-1], [2 ** 53]):
                result = handle({"action": "stage", "ids": invalid, "filters": {}}, folder)
                self.assertEqual(result["code"], "INVALID_EXPORT")
                self.assertEqual(read_json(folder / "export.json"), first)
                self.assertEqual(read_json(folder / "attempt.json")["revision"], first["revision"])
            handle({"action": "stage", "ids": [55, 89], "filters": {}}, folder)
            second = read_json(folder / "export.json")
            self.assertEqual(second["ids"], [55, 89])
            self.assertNotEqual(first["revision"], second["revision"])

    def test_host_protocol_accepts_only_one_bounded_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            sink = io.BytesIO()
            serve(io.BytesIO(struct.pack("<I", 200) + b"{}"), sink, Path(tmp))
            out = sink.getvalue()
            self.assertEqual(struct.unpack("<I",out[:4])[0], len(out) - 4)
            self.assertEqual(json.loads(out[4:]), {"ok": False, "code": "INVALID_REQUEST"})


@unittest.skipUnless(os.name == "nt", "Windows setup")
class SetupTests(unittest.TestCase):
    def test_repair_rollback_and_removal_preserve_nonconnector_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "Catalog"
            payload = root / "fixture-host.exe"
            payload.write_bytes(b"fixture first build")
            registry = DemoRegistry()
            helper = Helper(folder, registry, payload)
            self.assertEqual(helper.doctor(), "MISSING_HELPER")
            helper.install(["Chrome", "Firefox"], "")
            first = helper.state()["current"]
            self.assertEqual(helper.doctor(), "CONFIGURED")
            handle({"action":"stage", "ids":[551], "filters":{}}, folder)
            export = (folder / "export.json").read_bytes()
            registry.set("Chrome", None)
            self.assertEqual(helper.doctor(), "REGISTRATION_MISSING")
            payload.write_bytes(b"fixture second build")
            helper.install([], "unrelated input", repair=True)
            self.assertEqual(helper.state()["previous"], first)
            self.assertEqual(helper.doctor(), "CONFIGURED")
            helper.rollback()
            self.assertEqual(helper.state()["current"], first)
            helper.remove()
            self.assertFalse(registry.entries)
            self.assertEqual((folder / "export.json").read_bytes(), export)

    def test_conflicting_installation_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "fixture-host.exe"
            payload.write_bytes(b"fixture")
            registry = DemoRegistry()
            helper = Helper(root / "Catalog", registry, payload)
            helper.install(["Chrome"], "")
            registry.set("Chrome", "another fixture installation")
            self.assertEqual(helper.doctor(), "REGISTRATION_CONFLICT")
            with self.assertRaises(ValueError):
                helper.install([], "", repair=True)
            self.assertEqual(registry.get("Chrome"), "another fixture installation")

    def test_partial_registration_restores_original_state(self):
        class BrokenRegistry(DemoRegistry):
            def set(self, browser, value):
                if browser == "Firefox" and value:
                    raise OSError("fixture failure")
                super().set(browser, value)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "fixture-host.exe"
            payload.write_bytes(b"fixture")
            registry = BrokenRegistry()
            helper = Helper(root / "Catalog", registry, payload)
            with self.assertRaises(OSError):
                helper.install(["Chrome", "Firefox"], "")
            self.assertFalse(registry.entries)
            self.assertEqual(helper.doctor(), "MISSING_HELPER")
