"""Windows-only release signing. Keep the DPAPI key outside the repository."""
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "signing-tools"))
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_byte))]

def protect(data, decrypt=False):
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte)))
    result = Blob()
    crypt = ctypes.windll.crypt32
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))

def key_path():
    return Path(os.environ["LOCALAPPDATA"]) / "DarkForge" / "signing-key.dpapi"

def initialize(public_path):
    path = key_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        private = serialization.load_pem_private_key(protect(path.read_bytes(), True), password=None)
    else:
        private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption())
        with path.open("xb") as output:
            output.write(protect(pem))
    Path(public_path).write_bytes(private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))

def sign(exe, version, folder):
    private = serialization.load_pem_private_key(protect(key_path().read_bytes(), True), password=None)
    exe = Path(exe)
    payload = exe.read_bytes()
    manifest = json.dumps({"version": version, "filename": "DarkForge.exe",
        "size": len(payload), "sha256": hashlib.sha256(payload).hexdigest()},
        sort_keys=True, separators=(",", ":")).encode()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "dark-forge-update.json").write_bytes(manifest)
    (folder / "dark-forge-update.sig").write_bytes(private.sign(manifest, padding.PKCS1v15(), hashes.SHA256()))

if __name__ == "__main__":
    if sys.argv[1] == "init":
        initialize(sys.argv[2])
    elif sys.argv[1] == "sign":
        sign(sys.argv[2], sys.argv[3], sys.argv[4])
