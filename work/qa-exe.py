import json
import re
import subprocess
import time
import urllib.request
import urllib.error

exe = r"work\dist\DarkForge.exe"
process = subprocess.Popen([exe, "--no-browser"], creationflags=subprocess.CREATE_NO_WINDOW)
try:
    base = "http://127.0.0.1:8765"
    for _ in range(120):
        try:
            status = json.load(urllib.request.urlopen(base + "/api/status", timeout=2))
            break
        except (OSError, urllib.error.URLError):
            if process.poll() is not None:
                raise RuntimeError("Executável encerrou antes de iniciar.")
            time.sleep(0.25)
    else:
        raise RuntimeError("Servidor não iniciou.")
    assert status["application"] == "dark-forge" and status["ready"], status
    html = urllib.request.urlopen(base + "/").read().decode()
    assert 'id="mangaPromptStudio"' in html and "__DF_TOKEN__" not in html
    assert "comfyui" not in html.lower()
    token = re.search(r'name="df-token" content="([^"]+)"', html).group(1)
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/api/setup/start", data=b"{}"))
    except urllib.error.HTTPError as error:
        assert error.code == 403
    else:
        raise AssertionError("Requisição sem token aceita.")
    req = urllib.request.Request(base + "/api/ollama/pull", data=json.dumps({"model":"invalid"}).encode(),
        headers={"Origin":base, "X-Dark-Forge":token, "Content-Type":"application/json"})
    try:
        urllib.request.urlopen(req)
    except urllib.error.HTTPError as error:
        assert error.code == 400
    else:
        raise AssertionError("Modelo inválido aceito.")
    print("Executável Windows, HTML, Ollama e proteção de endpoints verificados.")
finally:
    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   creationflags=subprocess.CREATE_NO_WINDOW)
