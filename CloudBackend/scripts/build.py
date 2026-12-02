"""AWSへの接続なしでIaCとLambda配布物を生成する。"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infra"))
from template import template


def build():
    destination = ROOT / ".build"
    destination.mkdir(exist_ok=True)
    (destination / "template.json").write_text(json.dumps(template(), indent=2) + "\n")
    archive = destination / "lambda.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for source in sorted(p for p in (ROOT / "src").iterdir() if p.suffix in (".py", ".json")):
            entry = zipfile.ZipInfo(source.name, date_time=(2026, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(entry, source.read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    return destination, archive, digest


if __name__ == "__main__":
    directory, archive, digest = build()
    print(f"生成完了: {directory}\nLambda SHA-256: {digest}")
