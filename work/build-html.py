from pathlib import Path
import re
Path("outputs").mkdir(exist_ok=True)
ui = Path("work/interface.html").read_text(encoding="utf-8")
start = ui.index('<section id="mangaPromptStudio"')
end = ui.index("</section>", ui.index('<section id="studioHelp"')) + len("</section>")
ui = ui[:start] + Path("work/studio-help.html").read_text(encoding="utf-8") + ui[end:]
ui = ui.replace("Crie um rascunho editável usando o conceito e o roteiro acima. Com o servidor local, você também pode usar IA.", "Ao continuar, a IA local cria uma sequência editável a partir do conceito e do roteiro.")
ui = ui.replace("O rascunho por regras funciona direto no HTML.", "A IA local exige o aplicativo e o modelo Qwen3.")
ui = ui.replace('<option value="rules">Rascunho por regras</option><option value="ai" disabled>IA pelo servidor local</option>',
                '<option value="ai" selected>Ollama local</option><option value="rules">Rascunho manual por regras</option>')
scripts = ["anime.js", "prompt.js", "enrichment.js", "storyboard.js", "image-prompts.js", "studio-integration.js", "setup.js", "board-preview.js", "update-ui.js"]
html = ui.replace("</body></html>", "".join("<script>" + Path("work", name).read_text(encoding="utf-8") + "</script>" for name in scripts) + "</body></html>")
Path("outputs/Dark_Forge_3_4.html").write_text(html, encoding="utf-8")
for i, script in enumerate(re.findall(r"<script>(.*?)</script>", html, re.S)):
    Path(f"work/v3-check-{i}.js").write_text(script, encoding="utf-8")
