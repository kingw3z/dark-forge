import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import updater
from release_sign import sign

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.exe = self.root / "DarkForge.exe"
        self.exe.write_bytes(b"MZsigned-test-payload")
        sign(self.exe, "9.9.9", self.root)
        self.manifest = (self.root / "dark-forge-update.json").read_bytes()
        self.signature = (self.root / "dark-forge-update.sig").read_bytes()

    def tearDown(self):
        self.temp.cleanup()

    def test_signature_and_hash(self):
        data = updater.verify_manifest(self.manifest, self.signature)
        updater.verify_payload(self.exe, data)
        with self.assertRaises(ValueError):
            updater.verify_manifest(self.manifest + b" ", self.signature)
        self.exe.write_bytes(b"MZmodified-test-bytes")
        with self.assertRaises(ValueError):
            updater.verify_payload(self.exe, data)

    def test_download_and_stage(self):
        names = ["dark-forge-update.json", "dark-forge-update.sig", "DarkForge.exe"]
        prefix = "https://github.com/" + updater.REPOSITORY + "/releases/download/v9.9.9/"
        assets = [{"name": n, "browser_download_url": prefix+n} for n in names]
        responses = {prefix+names[0]: self.manifest, prefix+names[1]: self.signature}
        def small(url, limit):
            return responses[url] if url in responses else json.dumps({"assets": assets}).encode()
        with patch.object(updater, "small_url", side_effect=small), patch.object(updater, "open_url", return_value=io.BytesIO(self.exe.read_bytes())), patch.object(updater, "update_dir", return_value=self.root / "updates"):
            updater.LOCK.acquire()
            updater.check_worker()
            self.assertEqual(updater.STATE["status"], "ready", updater.STATE)
            updater.verify_payload(updater.STATE["payload"], json.loads(self.manifest))

    def test_apply_in_sandbox(self):
        target = self.root / "target" / "DarkForge.exe"
        target.parent.mkdir()
        target.write_bytes(b"MZold")
        with patch.object(updater.subprocess, "Popen") as launch:
            result = updater.apply_update([str(self.root / "dark-forge-update.json"),
                str(self.root / "dark-forge-update.sig"), str(self.exe), str(target), "99999999"])
            self.assertEqual(result, 0)
            self.assertEqual(target.read_bytes(), self.exe.read_bytes())
            launch.assert_called_once()

if __name__ == "__main__":
    unittest.main()
