import json
import re
import subprocess
import time
import urllib.error
import urllib.request

process = subprocess.Popen([r"work\dist\DarkForge.exe", "--no-browser"], creationflags=subprocess.CREATE_NO_WINDOW)
base = "http://127.0.0.1:8765"
try:
    for _ in range(120):
        try:
            html = urllib.request.urlopen(base + "/", timeout=2).read().decode()
            break
        except OSError:
            if process.poll() is not None:
                raise RuntimeError("O aplicativo encerrou.")
            time.sleep(.25)
    else:
        raise RuntimeError("O aplicativo não iniciou.")
    token = re.search(r'name="df-token" content="([^"]+)"', html).group(1)
    def post(path, body):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode(),
            headers={"Origin": base, "X-Dark-Forge": token, "Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req, timeout=600))
    status = json.load(urllib.request.urlopen(base + '/api/status', timeout=5))
    if not status.get('ready'):
        raise RuntimeError('O teste real exige Ollama e Qwen3 4B já instalados.')
    post('/api/setup/configure', {})
    for _ in range(60):
        status = json.load(urllib.request.urlopen(base + '/api/status', timeout=5))
        if status.get('setup', {}).get('stage') == 'ready':
            break
        time.sleep(.25)
    else:
        raise RuntimeError('A configuração não reutilizou o modelo instalado.')
    project = {"title":"Luz na praça", "concept":"Uma personagem observa uma luz azul atravessar a praça e reage com surpresa.",
        "style":"Anime 2D desenhado à mão", "setting":"Praça de pedra à noite", "geography":"Personagem à esquerda",
        "duration": 9, "aspect":"16:9", "characters":[]}
    project["enriched"] = post("/api/enrich", {"project":project,"count":3})["brief"]
    assert "Plano 3:" in project["enriched"] and "Base:" in project["enriched"]
    shots = post("/api/storyboard", {"project": project, "count": 3})["shots"]
    assert len(shots) == 3 and all(s.get("action") and s.get("camera") for s in shots)
    project["shots"] = [{**s, "start":i*3, "end":(i+1)*3} for i,s in enumerate(shots)]
    prompt = post("/api/prompt", {"project":project})["prompt"]
    assert all("SHOT %02d" % i in prompt for i in range(1,4))
    translated = post("/api/translate", {"fields":["A garota abre a janela."]})["fields"]
    assert len(translated) == 1 and "window" in translated[0].lower()
    print("Executável: configuração reutilizada, enriquecimento, storyboard, prompt e tradução local verificados.")
finally:
    subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
