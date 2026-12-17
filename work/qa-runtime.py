import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import runtime_setup as runtime

def archive_bytes(name="ollama.exe"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr(name, b"test executable")
    return data.getvalue()

class RuntimeTests(unittest.TestCase):
    def test_install_and_digest(self):
        content = archive_bytes()
        asset = {"name": "ollama-windows-amd64.zip", "size": len(content),
                 "digest": "sha256:" + hashlib.sha256(content).hexdigest(),
                 "browser_download_url": "https://github.com/ollama/ollama/releases/download/test/runtime.zip"}
        def response(request, **kwargs):
            return io.BytesIO(json.dumps({"assets": [asset]}).encode() if "api.github.com" in request.full_url else content)
        with tempfile.TemporaryDirectory() as directory, patch.object(runtime, "runtime_root", return_value=Path(directory)), patch.object(runtime.urllib.request, "urlopen", side_effect=response):
            updates = []
            runtime.install_runtime(lambda p, s: updates.append((p, s)))
            self.assertTrue(list(Path(directory).rglob("ollama.exe")))
            self.assertEqual(updates[-1][0], 100)
            asset["digest"] = "sha256:" + "0" * 64
            with self.assertRaises(ValueError):
                runtime.install_runtime(lambda *args: None)

    def test_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "test.zip"
            archive.write_bytes(archive_bytes("../outside.exe"))
            with self.assertRaises(ValueError):
                runtime.extract_checked(archive, Path(directory) / "out")

if __name__ == "__main__":
    unittest.main()
