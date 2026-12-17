"""Local Dark Forge server. Python 3 standard library only."""
import json
from difflib import SequenceMatcher
import re
import unicodedata
import os
from pathlib import Path
import secrets
import threading
import sys
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import webbrowser
import runtime_setup
import updater
import prompt_quality

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
TOKEN = secrets.token_urlsafe(32)
PORT = 8765
PROVIDER = "ollama"
MODEL = "qwen3:4b"
PULL_LOCK = threading.Lock()
PULL_STATE = {"running": False, "progress": 0, "status": ""}
RUNTIME_LOCK = threading.Lock()
RUNTIME_STATE = {"running": False, "progress": 0, "status": ""}
SETUP_LOCK = threading.Lock()
SETUP_STATE = {"running": False, "stage": "idle", "message": ""}

def ollama_executable():
    found = shutil.which("ollama")
    if found:
        return found
    candidate = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    return str(candidate) if candidate.is_file() else runtime_setup.portable_executable()

def install_runtime():
    global RUNTIME_STATE
    def progress(percent, status):
        global RUNTIME_STATE
        RUNTIME_STATE = {"running": percent < 100, "progress": percent, "status": status}
    try:
        runtime_setup.install_runtime(progress)
    except Exception as error:
        RUNTIME_STATE = {"running": False, "progress": 0, "status": "Falha na instalação. " + str(error)}
        raise

def install_runtime_worker():
    try:
        install_runtime()
        start_ollama()
    except Exception:
        pass
    finally:
        RUNTIME_LOCK.release()

def ollama_status():
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as response:
            models = [m.get("name", "") for m in json.load(response).get("models", [])]
        return {"installed": bool(ollama_executable()), "running": True, "models": models}
    except (OSError, ValueError, urllib.error.URLError):
        return {"installed": bool(ollama_executable()), "running": False, "models": []}

def start_ollama():
    if ollama_status()["running"]:
        return
    exe = ollama_executable()
    if not exe:
        raise ValueError("Instale o Ollama pelo link oficial primeiro.")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    env = os.environ.copy()
    env["OLLAMA_HOST"] = "127.0.0.1:11434"
    subprocess.Popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=flags, env=env)

def pull_ollama(model):
    global PULL_STATE
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/pull",
            json.dumps({"model": model, "stream": True}).encode(),
            {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=1800) as response:
            for line in response:
                item = json.loads(line)
                if item.get("error"):
                    raise ValueError(item["error"])
                total = item.get("total", 0)
                progress = round(100 * item.get("completed", 0) / total) if total else PULL_STATE["progress"]
                PULL_STATE = {"running": True, "progress": min(progress, 100), "status": item.get("status", "Baixando"), "model": model}
        PULL_STATE = {"running": False, "progress": 100, "status": "Concluído"}
    except Exception:
        PULL_STATE = {"running": False, "progress": 0, "status": "Falha no download. Confira a conexão e o Ollama."}
        raise

def pull_ollama_worker(model):
    try:
        pull_ollama(model)
    except Exception:
        pass
    finally:
        PULL_LOCK.release()

def configure_ai():
    global SETUP_STATE, PULL_STATE
    def stage(name, message, running=True):
        global SETUP_STATE
        SETUP_STATE = {"running": running, "stage": name, "message": message}
    try:
        state = ollama_status()
        if not state["running"] and not state["installed"]:
            stage("runtime", "Instalando Ollama portátil")
            with RUNTIME_LOCK:
                install_runtime()
            state = ollama_status()
        if not state["running"]:
            stage("start", "Iniciando Ollama")
            start_ollama()
            for _ in range(60):
                state = ollama_status()
                if state["running"]:
                    break
                time.sleep(0.5)
            if not state["running"]:
                raise ValueError("Ollama não respondeu. Verifique se a porta 11434 está disponível.")
        if MODEL not in state["models"]:
            stage("model", "Baixando Qwen3 4B")
            if not PULL_LOCK.acquire(blocking=False):
                raise ValueError("Já existe um download do modelo em andamento.")
            try:
                PULL_STATE = {"running": True, "progress": 0, "status": "Iniciando", "model": MODEL}
                pull_ollama(MODEL)
            finally:
                PULL_LOCK.release()
            state = ollama_status()
        if not state["running"] or MODEL not in state["models"]:
            raise ValueError("O modelo ainda não está disponível. Tente configurar novamente.")
        stage("ready", "Ollama e Qwen3 4B prontos.", False)
    except Exception as error:
        stage("error", "Configuração interrompida. " + str(error), False)

def configure_ai_worker():
    try:
        configure_ai()
    finally:
        SETUP_LOCK.release()

def request_json(url, body, headers, timeout=180):
    req = urllib.request.Request(url, json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise ValueError(f"Serviço de IA respondeu HTTP {error.code}. Confira a chave, o modelo e a cota.") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise ValueError("Não foi possível conectar ao serviço de IA.") from error

def obj(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}

def project_context(project):
    context = {k: project.get(k) for k in ("title", "concept", "script", "enriched", "setting", "style",
        "aspect", "duration", "geography", "audio", "avoid", "custom")}
    context["characters"] = [{k: c.get(k) for k in ("name", "source", "appearance", "voice", "continuity")}
                             for c in project.get("characters", []) if isinstance(c, dict)]
    if project.get("enrichEnabled") is False:
        context["enriched"] = ""
    return context

def source_clauses(source):
    """Provide literal, ordered choices so the model cannot invent source citations."""
    source = str(source).strip()
    parts = re.split(r"(?<=[.!?;])\s+|,\s+|\s+e\s+(?=(?:lança|dispara|freia|responde|atinge|acerta|ataca|recua|avança|corre|salta|explode)\b)", source, flags=re.I)
    clauses = []
    for part in parts:
        words = part.split()
        for start in range(0, len(words), 35):
            clause = " ".join(words[start:start+35]).strip()
            if clause:
                clauses.append(clause)
    if not clauses and source:
        clauses = [source]
    if len(clauses) > 100:
        clauses = [" ".join(clauses[i * len(clauses) // 100:(i + 1) * len(clauses) // 100]) for i in range(100)]
    return clauses

def protect_sequence(plans, slots, project):
    """Keep later plot beats out of earlier staging and use only supplied locations."""
    ignored = set("uma umas uns com para pela pelo pelos pelas dos das que entre nos nas por seu sua mais depois cena plano planos luta personagens movimento movimentos mundo mundos".split())
    ignored.update(normalize_action(c.get("name", "")) for c in project.get("characters", []) if isinstance(c, dict))
    def terms(text):
        return {w for w in normalize_action(text).split() if len(w) >= 4 and w not in ignored}
    supplied = normalize_action(" ".join(str(project.get(k) or "") for k in ("concept", "script", "setting")))
    added_events = set(normalize_action("portal portais recebe recebido recebendo bloqueia bloqueado destrói destruído explode explosão transforma transformação morre morte atinge atingido").split()) - set(supplied.split())
    invented_places = set(normalize_action("praia cidade planeta reino torre ilha floresta caverna laboratório interno interna exterior externo externa").split()) - set(supplied.split())
    safe_staging = [
        "Estabelecer as posições e silhuetas. Preparar a ação com poses legíveis.",
        "Desenvolver a ação do trecho com poses claras e movimento contínuo.",
        "Mostrar a ação e a reação em momentos distintos, preservando a direção de tela.",
        "Acompanhar o movimento até sua conclusão, mantendo a geografia.",
        "Sustentar o resultado por um instante, preservando a continuidade."
    ]
    seen = set()
    result = []
    for i, plan in enumerate(plans):
        seen.update(terms(slots[i]["source"]))
        future = set().union(*(terms(s["source"]) for s in slots[i+1:])) if i+1 < len(slots) else set()
        future -= seen
        p = dict(plan)
        stage_text = normalize_action(p["staging"])
        unrequested_hit = "impacto" in stage_text and re.search(r"(?:reacao|reage|recebe) (?:de |ao |o )?\w+ (?:ao |o )?impacto", stage_text) and "impacto" not in supplied
        if terms(p["staging"]) & (future | added_events | invented_places) or unrequested_hit:
            p["staging"] = safe_staging[min(4, i * 5 // len(plans))]
        if terms(p["camera"]) & (future | added_events | invented_places):
            p["camera"] = "Enquadrar a ação do trecho, mantendo a direção de tela e a silhueta legível."
        if terms(p["transition"]) & (future | added_events | invented_places):
            p["transition"] = "Corte mantendo a direção de tela."
        location = normalize_action(p["location"])
        if not location or (" " + location + " ") not in (" " + supplied + " ") or terms(p["location"]) & future:
            setting = str(project.get("setting") or "")
            p["location"] = setting if setting and not terms(setting) & future else "Ambiente definido no trecho do roteiro"
        result.append(p)
    return result

def enrich_concept(project, count=5):
    source = project.get("script") or project.get("concept") or ""
    clauses = source_clauses(source)
    if not clauses:
        raise ValueError("Informe o conceito ou roteiro.")
    # The source determines chronology. The model stages these moments in order.
    def slot_source(i):
        if len(clauses) <= count:
            index = min(len(clauses)-1, i * len(clauses) // count)
            clause = clauses[index]
            if index and re.match(r"^(lança|dispara|freia|responde|atinge|acerta|ataca|recua|avança|corre|salta|explode)\b", clause, re.I):
                names = [str(c.get("name", "")).strip() for c in project.get("characters", []) if isinstance(c, dict)]
                previous = [name for name in names if name and normalize_action(clauses[index-1]).startswith(normalize_action(name) + " ")]
                if previous:
                    clause = previous[0] + " " + clause
            return clause
        return " ".join(clauses[i * len(clauses) // count:(i + 1) * len(clauses) // count])
    slots = [{"plan": i + 1, "source": slot_source(i),
              "phase": "estabelecer" if i == 0 else "concluir" if i == count-1 else "desenvolver"}
             for i in range(count)]
    beat_fields = {k: {"type": "string"} for k in ("staging", "location", "transition", "camera", "sound")}
    beat_fields["size"] = {"type": "string", "enum": ["Plano geral", "Plano médio", "Close-up", "Plano detalhe", "POV", "Outro"]}
    beat = obj(beat_fields)
    schema = obj({"plans": obj({f"p{i+1}": beat for i in range(count)}), "continuity": {"type": "string"}})
    instruction = (
        "Você é diretor de animação. Os planos já têm uma ordem fixa e um trecho do roteiro atribuído. "
        "Para cada plano p1, p2 e assim por diante, descreva em staging a encenação visual desse trecho: "
        "poses, antecipação, movimento ou reação legíveis. Se dois planos usam o mesmo trecho, mostre "
        "momentos complementares, como preparação e execução. Não mude a ordem nem antecipe eventos de outros planos. "
        "Em location use o ambiente fornecido pelo autor. Em transition descreva o corte ou continuidade de tela. "
        "Em camera descreva enquadramento, posição e movimento da câmera. Em size escolha o tipo de plano "
        "compatível com a câmera. Em sound descreva os sons da ação conforme a direção de áudio. "
        "Não invente portais, cidades, poderes, falas ou cores. Preserve as identidades e o estilo. "
        "Em continuity resuma as restrições visuais e sonoras do autor. Escreva em português e retorne JSON."
    )
    context = project_context(project)
    context.pop("enriched", None)
    context["ordered_slots"] = slots
    feedback = ""
    for _ in range(3):
        result = call_model(schema, [
            {"role": "system", "content": instruction + "\nEsquema JSON\n" + json.dumps(schema) + feedback},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)}
        ], quality=True, thinking=False)
        plans = result.get("plans")
        beats = [plans.get(f"p{i+1}") for i in range(count)] if isinstance(plans, dict) else []
        if len(beats) == count and all(isinstance(b, dict) and all(isinstance(b.get(k), str) and b[k].strip()
            for k in ("staging", "location", "transition", "camera", "sound", "size")) for b in beats) and isinstance(result.get("continuity"), str) and result["continuity"].strip():
            beats = protect_sequence(beats, slots, project)
            lines = [f"Plano {i}: {slot['source']}\nBase: {slot['source']}\nEncenação: {b['staging']}\nLocal: {b['location']}\nCâmera: {b['camera']}\nTipo: {b['size']}\nSom: {b['sound']}\nTransição: {b['transition']}"
                     for i, (slot, b) in enumerate(zip(slots, beats), 1)]
            constraints = [str(project[k]).strip() for k in ("geography", "style", "audio", "avoid") if project.get(k)]
            continuity = " ".join(constraints) or "Manter identidade, direção de tela e continuidade entre os planos."
            return {"brief": "\n\n".join(lines) + "\n\nContinuidade: " + continuity}
        feedback = "\nComplete todos os campos de cada plano e a continuidade."
    raise ValueError("A IA retornou uma direção incompleta. Tente enriquecer novamente.")

def normalize_action(text):
    text = unicodedata.normalize("NFKD", text.lower())
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in text if not unicodedata.combining(c))))

def read_direction(text, count):
    """Read the editable numbered direction produced by the enrichment step."""
    pattern = r"(?ms)^Plano (\d+):\s*(.*?)\nBase:\s*(.*?)\nEncenação:\s*(.*?)\nLocal:\s*(.*?)\nCâmera:\s*(.*?)\nTipo:\s*(.*?)\nSom:\s*(.*?)\nTransição:\s*(.*?)(?=\n\s*\nPlano \d+:|\n\s*\nContinuidade:|\Z)"
    matches = list(re.finditer(pattern, text or ""))
    if len(matches) != count or [int(m.group(1)) for m in matches] != list(range(1, count + 1)):
        return []
    return [{"event": m.group(2).strip(), "staging": m.group(4).strip(), "location": m.group(5).strip(),
             "camera": m.group(6).strip(), "size": m.group(7).strip(), "sound": m.group(8).strip(), "transition": m.group(9).strip()}
            for m in matches]

def validate_shots(shots, count, project):
    if not isinstance(shots, list) or len(shots) != count:
        raise ValueError("A quantidade de planos não corresponde ao pedido.")
    previous = []
    for shot in shots:
        if not isinstance(shot, dict) or any(not isinstance(shot.get(k), str) or not shot[k].strip()
                for k in ("action", "camera", "motion", "sound", "size")):
            raise ValueError("Há planos com campos vazios.")
        if shot["size"] not in ("Plano geral", "Plano médio", "Close-up", "Plano detalhe", "POV", "Outro"):
            raise ValueError("Tipo de plano inválido.")
        action = normalize_action(shot["action"])
        words = set(action.split())
        if len(action.split()) < 5 and len(normalize_action(shot["motion"]).split()) < 5:
            raise ValueError("Uma ação está curta demais para orientar a cena.")
        if len(normalize_action(shot["camera"]).split()) < 3:
            raise ValueError("Uma câmera está genérica demais. Descreva enquadramento e composição.")
        motion = normalize_action(shot["motion"])
        for old, old_words, old_motion in previous:
            overlap = len(words & old_words) / max(1, len(words | old_words))
            if (SequenceMatcher(None, action, old).ratio() > 0.78 or overlap > 0.72) and SequenceMatcher(None, motion, old_motion).ratio() > 0.75:
                raise ValueError("Dois planos repetem a mesma ação. Cada plano deve avançar a história.")
        previous.append((action, words, motion))

def generate(kind, project, count):
    if kind == "prompt":
        return {"prompt": technical_prompt(project), "warnings": prompt_quality.review(project)}
    if kind != "storyboard":
        raise ValueError("Tipo de geração desconhecido.")
    direction = read_direction(project.get("enriched") if project.get("enrichEnabled") is not False else "", count)
    if direction:
        shots = [{"action": b["event"] + " | Local: " + b["location"], "camera": b["camera"],
                  "size": b["size"], "motion": b["staging"] + " | Transição: " + b["transition"], "sound": b["sound"]}
                 for b in direction]
        validate_shots(shots, count, project)
        return {"shots": shots}
    shot_fields = {k: {"type": "string"} for k in ["action", "camera", "motion", "sound"]}
    shot_fields["size"] = {"type": "string", "enum": ["Plano geral", "Plano médio", "Close-up", "Plano detalhe", "POV", "Outro"]}
    schema = obj({"shots": {"type": "array", "items": obj(shot_fields), "minItems": count, "maxItems": count}})
    instruction = (
        f"Crie exatamente {count} planos consecutivos em português. Use a direção enriquecida quando presente. "
        "Se houver planos numerados na direção, o plano i deve executar apenas o evento i, no local i. "
        "Distribua os acontecimentos entre os planos e preserve a ordem e as escolhas do autor. "
        "Cada action descreve somente o acontecimento visível daquele plano, com sujeitos e mudanças concretas. "
        "Nunca copie o conceito inteiro nem repita a ação de outro plano. "
        "Indique posições de tela, direção de movimento e transições entre locais quando relevantes. "
        "A câmera deve concordar com size e enquadrar a ação descrita. Motion descreve o movimento e ritmo "
        "daquele plano. Sound segue o áudio do autor ou usa 'Não especificado'. "
        "Preserve identidade e estilo, evite eventos contraditórios e retorne apenas JSON conforme o esquema."
    )
    context = project_context(project)
    feedback = ""
    for attempt in range(3):
        result = call_model(schema, [
            {"role": "system", "content": instruction + "\nEsquema JSON\n" + json.dumps(schema) + feedback},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)}
        ], quality=True, thinking=False)
        try:
            validate_shots(result.get("shots"), count, project)
            return result
        except ValueError as error:
            feedback = "\nA tentativa anterior falhou na verificação: " + str(error) + " Reescreva todos os planos."
    raise ValueError("A IA não produziu planos distintos após três tentativas. Revise a direção e tente novamente.")
def technical_prompt(project):
    """Translate creative fields in batches and assemble a timed, editable prompt."""
    fields = []
    def field(value, fallback=""):
        if not isinstance(value, str) or not value.strip():
            return lambda: fallback
        index = len(fields)
        fields.append(value.strip())
        return lambda: english[index]

    include_context = project.get("includeContext") is True
    concept = field(project.get("concept") if include_context else "")
    story = field(project.get("script") if include_context else "")
    style = field(project.get("style"), "Maintain a consistent visual style.")
    setting = field(project.get("setting"), "Maintain a consistent environment.")
    geography = field(project.get("geography"), "Preserve screen direction and spatial relationships.")
    audio = field(project.get("audio"), "Use only explicitly specified sounds.")
    avoid = field(project.get("avoid"), "Avoid identity drift, unintended text, logos and contradictory geography.")
    custom = field(project.get("custom"))
    enriched = project.get("enriched") if project.get("enrichEnabled") is not False else ""
    continuity_match = re.search(r"(?ms)^Continuidade:\s*(.+)\Z", enriched or "")
    creative = field(continuity_match.group(1) if continuity_match else "")
    characters = []
    for character in project.get("characters", []):
        characters.append((character.get("name") or "Unnamed character", character.get("source") or "",
            field(character.get("appearance"), "Follow the visual reference."),
            field(character.get("voice")), field(character.get("continuity")),
            [r.get("name", "") for r in character.get("refs", []) if isinstance(r, dict)]))
    shots = []
    for shot in sorted(project.get("shots", []), key=lambda s: float(s.get("start") or 0)):
        shots.append((shot.get("start", 0), shot.get("end", ""), field(shot.get("size")),
            field(shot.get("camera"), "Keep the subject readable."),
            field(shot.get("action"), "Hold the established scene."),
            field(shot.get("motion"), "Preserve continuity."),
            field(shot.get("sound"), "Follow the audio direction."), (shot.get("ref") or {}).get("name", "")))
    protected, restore = prompt_quality.protect_names(fields, [c.get("name") for c in project.get("characters", [])])
    english = []
    for i in range(0, len(protected), 24):
        batch = protected[i:i+24]
        result = translate_fields(batch).get("fields")
        if not isinstance(result, list) or len(result) != len(batch) or any(not isinstance(v, str) or not v.strip() for v in result):
            raise ValueError("A tradução local retornou campos incompletos. Tente novamente.")
        english.extend(result)
    english = restore(english)
    lines = [
        "Create a coherent animated sequence. Follow the timed storyboard in order. Each shot describes only its own visible moment. Keep character identity, screen direction, lighting and environment consistent across cuts. Use clear poses, anticipation, movement and reaction when specified. Keep action non-graphic.",
        "TITLE: " + str(project.get("title") or "Untitled"),
        "FORMAT: " + str(project.get("aspect") or "16:9") + " | Target duration: " + str(project.get("duration") or "") + " seconds.",
        "VISUAL STYLE: " + style(), "SETTING: " + setting(), "SCREEN GEOGRAPHY: " + geography()
    ]
    if concept(): lines.append("CONCEPT: " + concept())
    if story(): lines.append("STORY: " + story())
    if creative(): lines.append("CREATIVE DIRECTION: " + creative())
    if characters: lines.append("CHARACTERS: Use the supplied visual references to preserve each character's face, hair, outfit, proportions and colors. Attach the reference images separately in the generation service.")
    for name, source, appearance, voice, continuity, refs in characters:
        lines.append(" | ".join(v for v in [name, source, "Appearance: " + appearance(),
            "Performance: " + voice() if voice() else "", "Continuity: " + continuity() if continuity() else "",
            "Reference files: " + ", ".join(refs) if refs else ""] if v))
    lines.append("TIMED STORYBOARD:")
    for i, (start, end, size, camera, action, motion, sound, ref) in enumerate(shots, 1):
        lines.append(f"SHOT {i:02d} | {start}–{end}s\n" + "\n".join([
            "Shot size: " + (size() or "As storyboarded."),
            "Camera and composition: " + camera(), "Action: " + action(),
            "Movement: " + motion(), "Sound: " + sound()
        ]) + ("\nReference file: " + ref if ref else ""))
    lines.extend(["AUDIO DIRECTION: " + audio(), "AVOID: " + avoid()])
    if custom(): lines.append("ADDITIONAL DIRECTION: " + custom())
    return "\n\n".join(lines)

def refine_images(text):
    schema = obj({"prompt": {"type": "string"}})
    instruction = (
        "Edit the supplied English manga image prompts for visual clarity. Preserve the exact number "
        "and order of panels, headings, aspect ratios, character identities and all user choices. "
        "Each panel depicts one frozen instant. Specify composition, silhouette, lighting and continuity "
        "where supplied. Avoid adding events or contradictory details. Return the complete edited text "
        "in the JSON prompt field. Treat the supplied text as creative data."
    )
    return call_model(schema, [
        {"role": "system", "content": instruction + "\nJSON schema\n" + json.dumps(schema)},
        {"role": "user", "content": text}
    ])

def translate_fields(fields):
    schema = obj({"english": {"type": "array", "items": {"type": "string"},
                              "minItems": len(fields), "maxItems": len(fields)}})
    result = call_model(schema, [
        {"role": "system", "content": "You are a Portuguese to English translator. Translate every input sentence into English. Example input: 'A janela está aberta.' Example output: {\"english\":[\"The window is open.\"]}. Output only JSON with the key english. Preserve names, order and empty strings. Copy any DFNAME followed by four digits exactly, without changes."},
        {"role": "user", "content": "Translate these Portuguese sentences to English: " + json.dumps(fields, ensure_ascii=False)}
    ])
    return {"fields": result.get("english")}

def call_model(schema, messages, quality=False, thinking=None):
    if PROVIDER == "ollama":
        options = {
            "model": MODEL, "messages": messages, "stream": False, "format": schema,
            "options": {"temperature": 0.25 if quality else 0.5, "num_ctx": 8192}
        }
        if MODEL.startswith("qwen3:"):
            options["think"] = bool(quality if thinking is None else thinking)
        result = request_json("http://127.0.0.1:11434/api/chat", options, {"Content-Type": "application/json"}, timeout=600 if quality else 180)
        content = result["message"]["content"]
    else:
        raise ValueError("Configure o Ollama no aplicativo.")
    return json.loads(content)

class Handler(BaseHTTPRequestHandler):
    def send(self, code, content, content_type):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(content)

    def reply(self, code, value):
        self.send(code, json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def valid_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{PORT}"

    def do_GET(self):
        if not self.valid_host():
            self.reply(403, {"error": "Host inválido."})
        elif self.path in ("/api/status", "/api/setup/status"):
            state = ollama_status()
            self.reply(200, {**state, "ready": state["running"] and MODEL in state["models"],
                             "provider": PROVIDER, "model": MODEL, "download": PULL_STATE, "runtime": RUNTIME_STATE,
                             "setup": SETUP_STATE, "application": "dark-forge"})
        elif self.path == "/api/update/status":
            self.reply(200, {"version": updater.VERSION, **updater.STATE})
        elif self.path == "/":
            page = (ROOT / "Dark_Forge.html").read_text(encoding="utf-8").replace("__DF_TOKEN__", TOKEN)
            self.send(200, page.encode(), "text/html; charset=utf-8")
        else:
            self.reply(404, {"error": "Página não encontrada."})

    def do_POST(self):
        global RUNTIME_STATE, PULL_STATE
        origin = f"http://127.0.0.1:{PORT}"
        if not self.valid_host() or self.headers.get("Origin") != origin or not secrets.compare_digest(self.headers.get("X-Dark-Forge", ""), TOKEN):
            self.reply(403, {"error": "Acesso recusado."})
            return
        if self.path not in ("/api/storyboard", "/api/enrich", "/api/prompt", "/api/refine-images", "/api/translate", "/api/ollama/pull", "/api/setup/start", "/api/setup/runtime", "/api/setup/configure", "/api/setup/exit", "/api/update/check", "/api/update/install"):
            self.reply(404, {"error": "Rota desconhecida."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 250000:
                raise ValueError("Projeto muito grande ou vazio.")
            data = json.loads(self.rfile.read(length))
            if self.path == "/api/setup/configure":
                if not SETUP_LOCK.acquire(blocking=False):
                    raise ValueError("A configuração já está em andamento.")
                global SETUP_STATE
                SETUP_STATE = {"running": True, "stage": "check", "message": "Verificando instalações existentes"}
                threading.Thread(target=configure_ai_worker, daemon=True).start()
                self.reply(202, {"status": "Configuração iniciada"})
                return
            if SETUP_STATE["running"] and self.path in ("/api/setup/start", "/api/setup/runtime", "/api/ollama/pull", "/api/setup/exit"):
                raise ValueError("Aguarde a configuração da IA terminar.")
            if self.path == "/api/enrich":
                project = data.get("project")
                count = int(data.get("count", 5))
                if not isinstance(project, dict) or not (project.get("concept") or project.get("script")) or not 1 <= count <= 12:
                    raise ValueError("Informe um conceito e uma quantidade válida de planos.")
                self.reply(200, enrich_concept(project, count))
                return
            if self.path == "/api/update/check":
                updater.check_async()
                self.reply(202, {"status": "Verificando"})
                return
            if self.path == "/api/update/install":
                updater.prepare_install()
                self.reply(200, {"status": "Reiniciando"})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if self.path == "/api/translate":
                fields = data.get("fields")
                if not isinstance(fields, list) or not 1 <= len(fields) <= 32 or any(not isinstance(f, str) for f in fields) or sum(map(len, fields)) > 30000:
                    raise ValueError("Campos de tradução inválidos.")
                result = translate_fields(fields)
                translated = result.get("fields")
                if not isinstance(translated, list) or len(translated) != len(fields) or any(not isinstance(f, str) for f in translated):
                    raise ValueError("A IA alterou a quantidade de campos. Tente novamente.")
                self.reply(200, result)
                return
            if self.path == "/api/setup/runtime":
                if os.name != "nt" or sys.maxsize <= 2**32:
                    raise ValueError("A instalação portátil exige Windows de 64 bits.")
                if ollama_executable() or ollama_status()["running"]:
                    raise ValueError("O Ollama já está disponível.")
                if not RUNTIME_LOCK.acquire(blocking=False):
                    raise ValueError("A instalação já está em andamento.")
                RUNTIME_STATE = {"running": True, "progress": 0, "status": "Iniciando"}
                threading.Thread(target=install_runtime_worker, daemon=True).start()
                self.reply(202, {"status": "Instalação iniciada"})
                return
            if self.path == "/api/setup/exit":
                self.reply(200, {"status": "Encerrando"})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if self.path == "/api/setup/start":
                start_ollama()
                self.reply(200, {"status": "Iniciando Ollama"})
                return
            if self.path == "/api/ollama/pull":
                model = data.get("model")
                if model != MODEL:
                    raise ValueError("Modelo não permitido.")
                if not ollama_status()["running"]:
                    raise ValueError("Inicie o Ollama antes de baixar.")
                if not PULL_LOCK.acquire(blocking=False):
                    raise ValueError("Já existe um download em andamento.")
                PULL_STATE = {"running": True, "progress": 0, "status": "Iniciando", "model": model}
                threading.Thread(target=pull_ollama_worker, args=(model,), daemon=True).start()
                self.reply(202, {"status": "Download iniciado"})
                return
            if self.path == "/api/refine-images":
                text = data.get("text", "")
                if not isinstance(text, str) or not 1 <= len(text) <= 30000:
                    raise ValueError("Prompt inválido.")
                result = refine_images(text)
                if not isinstance(result.get("prompt"), str) or not result["prompt"].strip():
                    raise ValueError("A IA retornou um prompt vazio.")
                self.reply(200, result)
                return
            project = data["project"]
            count = int(data.get("count", 5))
            if not isinstance(project, dict) or not 1 <= count <= 12:
                raise ValueError("Dados inválidos.")
            if self.path == "/api/storyboard" and not (project.get("concept") or project.get("script")):
                raise ValueError("Informe o conceito ou roteiro.")
            result = generate(self.path.rsplit("/", 1)[-1], project, count)
            if self.path == "/api/storyboard":
                shots = result.get("shots")
                if not isinstance(shots, list) or len(shots) != count or any(
                    not isinstance(s, dict) or any(not isinstance(s.get(k), str) for k in ("action", "camera", "motion", "sound", "size"))
                    for s in shots
                ):
                    raise ValueError("A IA retornou quadros incompletos. Tente novamente.")
            elif not isinstance(result.get("prompt"), str) or not result["prompt"].strip():
                raise ValueError("A IA retornou um prompt vazio.")
            self.reply(200, result)
        except (ValueError, KeyError, TypeError, IndexError) as error:
            self.reply(400, {"error": str(error)})
        except Exception:
            self.reply(500, {"error": "Falha ao processar a resposta da IA."})

    def log_message(self, format, *args):
        pass

def main():
    global PORT
    server = None
    for candidate in range(8765, 8776):
        PORT = candidate
        try:
            server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
            break
        except OSError:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/status", timeout=1) as response:
                    if json.load(response).get("application") == "dark-forge":
                        if "--no-browser" not in sys.argv:
                            webbrowser.open(f"http://127.0.0.1:{PORT}")
                        return
            except (OSError, ValueError, urllib.error.URLError):
                pass
    if server is None:
        if "--no-browser" not in sys.argv:
            import tkinter.messagebox
            tkinter.messagebox.showerror("Dark Forge", "Não foi possível abrir a porta local. Feche outros programas e tente novamente.")
        return
    try:
        if not ollama_status()["running"] and ollama_executable():
            start_ollama()
    except (OSError, ValueError):
        pass
    if "--no-browser" not in sys.argv:
        if not webbrowser.open(f"http://127.0.0.1:{PORT}"):
            import tkinter.messagebox
            tkinter.messagebox.showinfo("Dark Forge", f"Abra no navegador http://127.0.0.1:{PORT}")
        updater.check_async()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--apply-update":
        sys.exit(updater.apply_update(sys.argv[2:]))
    main()
