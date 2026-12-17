"""Signed GitHub release updater. No privileged operations or shell execution."""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if not getattr(sys, "frozen", False):
    sys.path.insert(0, str(Path(__file__).resolve().parent / "signing-tools"))
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

VERSION = "3.5.0"
REPOSITORY = "kingw3z/dark-forge"
MAX_EXE = 100 * 1024 * 1024
LOCK = threading.Lock()
STATE = {"status": "idle", "message": "Aguardando verificação.", "progress": 0}

def update_dir():
    return Path(os.environ["LOCALAPPDATA"]) / "DarkForge" / "updates"

def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,5}\.\d{1,5}\.\d{1,5}", value):
        raise ValueError("Versão inválida.")
    return tuple(map(int, value.split(".")))

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        allowed = ("github.com", "api.github.com", "release-assets.githubusercontent.com",
                   "objects.githubusercontent.com", "github-releases.githubusercontent.com")
        if parsed.scheme != "https" or parsed.hostname not in allowed:
            raise ValueError("Redirecionamento de atualização recusado.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

OPENER = urllib.request.build_opener(SafeRedirect())

def open_url(url):
    return OPENER.open(urllib.request.Request(url, headers={"User-Agent": "DarkForge-Updater/3.2"}), timeout=60)

def small_url(url, limit):
    with open_url(url) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Arquivo de atualização muito grande.")
    return data

def verify_manifest(manifest, signature):
    key = serialization.load_pem_public_key((ROOT / "update-public.pem").read_bytes())
    try:
        key.verify(signature, manifest, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature as error:
        raise ValueError("Assinatura da atualização inválida.") from error
    data = json.loads(manifest)
    version_tuple(data.get("version"))
    if data.get("filename") != "DarkForge.exe" or type(data.get("size")) is not int or not 0 < data["size"] <= MAX_EXE or not re.fullmatch(r"[a-f0-9]{64}", str(data.get("sha256", ""))):
        raise ValueError("Manifesto de atualização inválido.")
    return data

def verify_payload(path, data):
    path = Path(path)
    if path.stat().st_size != data["size"]:
        raise ValueError("Tamanho da atualização inválido.")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        if source.read(2) != b"MZ":
            raise ValueError("Executável inválido.")
        source.seek(0)
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != data["sha256"]:
        raise ValueError("Hash da atualização inválido.")

def set_state(status, message, progress=0, **extra):
    global STATE
    STATE = {"status": status, "message": message, "progress": progress, **extra}

def check_worker():
    try:
        set_state("checking", "Verificando atualizações…")
        raw = small_url(f"https://api.github.com/repos/{REPOSITORY}/releases/latest", 1024 * 1024)
        release = json.loads(raw)
        assets = {a["name"]: a["browser_download_url"] for a in release.get("assets", [])}
        prefix = f"https://github.com/{REPOSITORY}/releases/download/"
        names = ("dark-forge-update.json", "dark-forge-update.sig", "DarkForge.exe")
        if any(not assets.get(n, "").startswith(prefix) or not assets[n].endswith("/" + n) for n in names):
            raise ValueError("A versão publicada não contém os arquivos assinados.")
        manifest = small_url(assets[names[0]], 16384)
        signature = small_url(assets[names[1]], 1024)
        data = verify_manifest(manifest, signature)
        if version_tuple(data["version"]) <= version_tuple(VERSION):
            set_state("current", "Você está na versão atual.")
            return
        folder = update_dir()
        folder.mkdir(parents=True, exist_ok=True)
        prefix_path = folder / ("v" + data["version"] + "-" + data["sha256"][:16])
        exe = Path(str(prefix_path) + ".exe")
        if not exe.exists():
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as output:
                part = Path(output.name)
                try:
                    count = 0
                    with open_url(assets[names[2]]) as response:
                        while chunk := response.read(1024 * 1024):
                            count += len(chunk)
                            if count > data["size"]:
                                raise ValueError("Download excedeu o tamanho assinado.")
                            output.write(chunk)
                            set_state("downloading", "Baixando atualização verificada…", int(count * 100 / data["size"]))
                except Exception:
                    output.close()
                    part.unlink(missing_ok=True)
                    raise
            try:
                verify_payload(part, data)
                os.replace(part, exe)
            finally:
                part.unlink(missing_ok=True)
        verify_payload(exe, data)
        manifest_path = Path(str(prefix_path) + ".json")
        signature_path = Path(str(prefix_path) + ".sig")
        manifest_path.write_bytes(manifest)
        signature_path.write_bytes(signature)
        set_state("ready", "Atualização " + data["version"] + " pronta para instalar.", 100,
                  manifest=str(manifest_path), signature=str(signature_path), payload=str(exe))
    except urllib.error.HTTPError as error:
        set_state("unavailable", "Atualizações indisponíveis no momento." if error.code == 404 else "Falha ao consultar atualizações.")
    except Exception:
        set_state("error", "Não foi possível verificar a atualização. Nenhum arquivo foi executado.")
    finally:
        LOCK.release()

def check_async():
    if not getattr(sys, "frozen", False):
        set_state("unavailable", "Atualizações disponíveis no aplicativo Windows.")
    elif LOCK.acquire(blocking=False):
        threading.Thread(target=check_worker, daemon=True).start()

def prepare_install():
    state = STATE.copy()
    if state.get("status") != "ready" or not getattr(sys, "frozen", False):
        raise ValueError("Nenhuma atualização verificada disponível.")
    data = verify_manifest(Path(state["manifest"]).read_bytes(), Path(state["signature"]).read_bytes())
    if version_tuple(data["version"]) <= version_tuple(VERSION):
        raise ValueError("A versão não é mais recente.")
    verify_payload(state["payload"], data)
    folder = update_dir()
    helper = folder / ("apply-" + secrets.token_hex(8) + ".exe")
    shutil.copyfile(sys.executable, helper)
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    subprocess.Popen([str(helper), "--apply-update", state["manifest"], state["signature"], state["payload"],
                      str(Path(sys.executable).resolve()), str(os.getpid())], env=env,
                     creationflags=subprocess.CREATE_NO_WINDOW)

def apply_update(args):
    """Runs in a separate copy after the original process exits."""
    if os.name != "nt" or len(args) != 5:
        return 1
    manifest, signature, payload, target, pid = args
    target = Path(target)
    try:
        if not target.is_absolute() or target.name.lower() != "darkforge.exe" or not target.is_file():
            return 1
        data = verify_manifest(Path(manifest).read_bytes(), Path(signature).read_bytes())
        if version_tuple(data["version"]) <= version_tuple(VERSION):
            return 1
        verify_payload(payload, data)
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x00100000, False, int(pid))
        if handle:
            result = kernel.WaitForSingleObject(handle, 120000)
            kernel.CloseHandle(handle)
            if result != 0:
                return 1
        with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as tmp:
            staged = Path(tmp.name)
        backup = Path(str(staged) + ".backup")
        try:
            shutil.copyfile(payload, staged)
            verify_payload(staged, data)
            shutil.copyfile(target, backup)
            for attempt in range(30):
                try:
                    os.replace(staged, target)
                    break
                except PermissionError:
                    time.sleep(1)
            else:
                return 1
            try:
                env = os.environ.copy()
                env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
                subprocess.Popen([str(target)], cwd=target.parent, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
            except OSError:
                os.replace(backup, target)
                raise
            return 0
        finally:
            staged.unlink(missing_ok=True)
            backup.unlink(missing_ok=True)
    except Exception:
        return 1
