"""Optional Windows x64 Ollama runtime from official GitHub releases."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tempfile
import urllib.request
import zipfile

def runtime_root():
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local"))) / "DarkForge" / "runtime"

def portable_executable():
    root = runtime_root()
    if root.is_dir():
        for folder in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if folder.is_dir() and not folder.name.startswith("."):
                found = next(folder.rglob("ollama.exe"), None)
                if found:
                    return str(found)
    return None

def extract_checked(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            path = PurePosixPath(item.filename.replace("\\", "/"))
            if path.is_absolute() or ".." in path.parts or any(":" in part for part in path.parts):
                raise ValueError("Arquivo de instalação inválido.")
            if stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError("Links não são permitidos no instalador.")
        z.extractall(destination)

def install_runtime(progress):
    headers = {"User-Agent": "DarkForge/3.1", "Accept": "application/vnd.github+json"}
    req = urllib.request.Request("https://api.github.com/repos/ollama/ollama/releases/latest", headers=headers)
    with urllib.request.urlopen(req, timeout=30) as response:
        release = json.load(response)
    asset = next((a for a in release.get("assets", []) if a.get("name") == "ollama-windows-amd64.zip"), None)
    if not asset or not asset.get("digest", "").startswith("sha256:"):
        raise ValueError("A versão oficial não forneceu o arquivo ou a verificação SHA-256.")
    url = asset["browser_download_url"]
    if not url.startswith("https://github.com/ollama/ollama/releases/download/"):
        raise ValueError("Origem do download inválida.")
    root = runtime_root()
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".install-", dir=root) as temporary:
        temp = Path(temporary)
        archive = temp / "runtime.zip"
        digest = hashlib.sha256()
        downloaded = 0
        total = int(asset.get("size", 0))
        req = urllib.request.Request(url, headers={"User-Agent": "DarkForge/3.1"})
        with urllib.request.urlopen(req, timeout=120) as response, archive.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
                downloaded += len(chunk)
                progress(min(95, int(downloaded * 95 / total)) if total else 0, "Baixando Ollama")
        if digest.hexdigest() != asset["digest"].split(":", 1)[1] or (total and downloaded != total):
            raise ValueError("A verificação do download falhou.")
        progress(96, "Verificando e extraindo")
        unpacked = temp / "unpacked"
        extract_checked(archive, unpacked)
        if not next(unpacked.rglob("ollama.exe"), None):
            raise ValueError("Executável do Ollama ausente.")
        target = root / ("ollama-" + digest.hexdigest()[:16])
        if not target.exists():
            shutil.move(str(unpacked), str(target))
    progress(100, "Ollama instalado")
