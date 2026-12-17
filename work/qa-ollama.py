import json
import server

server.PROVIDER = "ollama"
server.MODEL = "qwen3:4b"
project = {
    "title": "Luz na praça",
    "concept": "Uma personagem observa uma luz azul atravessar uma praça à noite e reage com surpresa.",
    "setting": "Praça de pedra, luz azul e dourada.",
    "style": "Anime 2D cinematográfico.",
    "geography": "A personagem permanece à esquerda.",
    "duration": 9, "aspect": "16:9", "characters": []
}
shots = server.generate("storyboard", project, 3)["shots"]
assert len(shots) == 3 and all(all(isinstance(s.get(k), str) and s[k].strip()
    for k in ("action", "camera", "motion", "sound", "size")) for s in shots)
project["shots"] = [{**s, "start": i * 3, "end": (i + 1) * 3} for i, s in enumerate(shots)]
prompt = server.generate("prompt", project, 3)["prompt"]
assert isinstance(prompt, str) and len(prompt) > 100
print(json.dumps({"shots": shots, "prompt": prompt}, ensure_ascii=False, indent=2))
