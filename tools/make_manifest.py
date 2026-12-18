"""بيعمل dist/manifest.json بعد البناء: الإصدار، وهاش كل exe، ورابطه، وملاحظات الإصدار والإشعارات من release.json."""
import hashlib
import json
import sys
from pathlib import Path

REPO = "MohammadSalem-7/mini-assistants"
root = Path(__file__).resolve().parent.parent
version = (root / "version.txt").read_text(encoding="utf-8").strip()
release = json.loads((root / "release.json").read_text(encoding="utf-8"))
tag = sys.argv[1] if len(sys.argv) > 1 else f"v{version}"
characters = {}
for folder in sorted((root / "characters").iterdir()):
    exe = json.loads((folder / "character.json").read_text(encoding="utf-8"))["exe"] + ".exe"
    path = root / "dist" / exe
    characters[folder.name] = {
        "file": exe, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "url": f"https://github.com/{REPO}/releases/download/{tag}/{exe}"}
manifest = {"version": version, "notes": release.get("notes", ""),
            "notices": release.get("notices", []), "characters": characters}
(root / "dist" / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(manifest, ensure_ascii=False, indent=1))
