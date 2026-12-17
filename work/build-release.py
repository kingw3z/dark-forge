from pathlib import Path
import shutil
import sys
import zipfile

root = Path.cwd()
stage = root / "work" / "release-32"
stage.mkdir(exist_ok=True)
shutil.copyfile(root / "outputs" / "Dark_Forge_3_2.html", stage / "Dark_Forge.html")
for name in ("server.py", "runtime_setup.py", "updater.py", "update-public.pem"):
    shutil.copyfile(root / "work" / name, stage / name)
readme = """DARK FORGE 3.2

1. Extraia todos os arquivos do ZIP.
2. Abra DarkForge.exe. A interface abre no navegador.
3. Se o assistente local não estiver pronto, clique em Instalar Ollama
   e depois em Baixar Qwen3 4B. Os downloads exigem internet e espaço livre.
4. Escreva o conceito e avance. A IA cria o storyboard automaticamente.
   Revise cada quadro e gere o prompt em inglês na etapa de entrega.
5. A aba Imagens de mangá é opcional. Ela produz prompts de texto.
6. Para encerrar, use Modelos e conexões > Encerrar Dark Forge.

O aplicativo verifica atualizações no GitHub ao abrir. Quando houver uma
versão assinada disponível, ela será baixada e poderá ser instalada em
Modelos e conexões > Atualizações. A instalação reinicia o aplicativo.

O Ollama e o modelo ficam no computador. O instalador portátil é destinado
ao Windows x64. O download do runtime pode usar cerca de 1,8 GB e o modelo
cerca de 2,5 GB. Se o Ollama já estiver instalado, ele será reutilizado.
O executável foi criado localmente e não possui assinatura digital.
Busca de personagens e tradução podem usar serviços externos.
"""
(stage / "LEIA-ME.txt").write_text(readme, encoding="utf-8")
sys.path.insert(0, str(root / "work" / "build-tools"))
sys.path.insert(0, str(root / "work" / "signing-tools"))
import PyInstaller.__main__
PyInstaller.__main__.run([
    str(stage / "server.py"), "--onefile", "--noconsole", "--name", "DarkForge",
    "--add-data", str(stage / "Dark_Forge.html") + ";.",
    "--add-data", str(stage / "update-public.pem") + ";.",
    "--paths", str(root / "work" / "signing-tools"),
    "--paths", str(stage), "--distpath", str(root / "work" / "dist"),
    "--workpath", str(root / "work" / "pyinstaller-build-32"),
    "--specpath", str(root / "work" / "spec"), "--noconfirm"
])
shutil.copyfile(root / "work" / "dist" / "DarkForge.exe", stage / "DarkForge.exe")
with zipfile.ZipFile(root / "outputs" / "Dark_Forge_3_2_PC.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for name in ("DarkForge.exe", "LEIA-ME.txt"):
        archive.write(stage / name, name)
print("Pacote criado.")
sys.path.insert(0, str(root / "work"))
from release_sign import sign
sign(stage / "DarkForge.exe", "3.2.0", root / "work" / "release-assets")
shutil.copyfile(stage / "DarkForge.exe", root / "work" / "release-assets" / "DarkForge.exe")
