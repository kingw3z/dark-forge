"""Prepare a signed release payload for the GitHub Actions publishing branch."""
import argparse
import json
from pathlib import Path
import re
import shutil

import updater

parser = argparse.ArgumentParser()
parser.add_argument("--assets", type=Path, required=True)
parser.add_argument("--target", required=True, help="Full main commit SHA")
args = parser.parse_args()
if not re.fullmatch(r"[0-9a-f]{40}", args.target):
    parser.error("Informe o SHA completo do commit de main.")
manifest = (args.assets / "dark-forge-update.json").read_bytes()
signature = (args.assets / "dark-forge-update.sig").read_bytes()
info = updater.verify_manifest(manifest, signature)
exe = (args.assets / "DarkForge.exe").read_bytes()
import hashlib
if len(exe) != info["size"] or hashlib.sha256(exe).hexdigest() != info["sha256"]:
    raise ValueError("O executável não corresponde ao manifesto assinado.")
dest = Path(".release-payload")
dest.mkdir(exist_ok=False)
(dest / "release.json").write_text(json.dumps({"version": info["version"], "target": args.target}), encoding="utf8")
for name in ("dark-forge-update.json", "dark-forge-update.sig"):
    shutil.copyfile(args.assets / name, dest / name)
for i in range(0, len(exe), 393216):
    (dest / f"part-{i // 393216:04d}").write_bytes(exe[i:i+393216])
print(f"Payload preparado. Envie apenas .release-payload para a branch release-payload-{info['version']}.")
