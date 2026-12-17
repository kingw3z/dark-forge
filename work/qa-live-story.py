import json
from pathlib import Path
import server

project = {
    "title":"Goku Vs Saitama", "duration":40, "aspect":"16:9",
    "concept":"Goku luta contra Saitama na Terra, passando por locais icônicos dos dois animes e terminando no espaço.",
    "script":"A luta alterna entre os mundos de Dragon Ball e One-Punch Man. Saitama acerta Goku com um soco sério. Goku freia no espaço e lança um Kamehameha na direção de Saitama.",
    "setting":"Locais icônicos dos dois mundos, depois o espaço.",
    "style":"Anime 2D desenhado à mão, contornos finos irregulares, cores chapadas, smear frames e quadros de impacto.",
    "geography":"Manter a direção de tela e a posição relativa dos personagens.",
    "characters":[{"name":"Goku","source":"Dragon Ball"},{"name":"Saitama","source":"One-Punch Man"}],
    "audio":"Música tensa e diálogos em japonês.", "avoid":"Não alterar os personagens principais."
}
brief = server.enrich_concept(project, 5)["brief"]
Path("work/qa-live-brief.txt").write_text(brief, encoding="utf-8")
project["enriched"] = brief
shots = server.generate("storyboard", project, 5)["shots"]
server.validate_shots(shots, 5, project)
result = {"brief":brief, "shots":shots}
Path("work/qa-live-story-result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("Enriquecimento e cinco planos distintos validados com Ollama.")
