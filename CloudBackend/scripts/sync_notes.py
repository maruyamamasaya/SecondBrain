"""選択したフォルダの資料をAPI経由で差分取り込み。原本には書き込まない。"""
import argparse
import getpass
import hashlib
import json
import time
import uuid
from pathlib import Path
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--api-url", required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    parsed = urlparse(args.api_url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".amazonaws.com") or parsed.path not in ("", "/"):
        parser.error("IaCが出力したHTTPSのAPI URLを指定してください")
    folder = args.folder.resolve(strict=True)
    if not folder.is_dir():
        parser.error("フォルダを指定してください")
    files = []
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in (".md", ".markdown", ".txt"):
            continue
        relative = path.relative_to(folder)
        if any(part.startswith(".") for part in relative.parts):
            continue
        # symlinkを含む親ディレクトリ経由で範囲外を読まない。
        if folder not in path.resolve().parents:
            continue
        content = path.read_text(encoding="utf-8").strip()
        if not content or len(content.encode()) > 150_000:
            raise SystemExit(f"空または150KB超の資料があります: {relative}")
        files.append((relative.as_posix(), content))
    if len(files) > 200:
        raise SystemExit("対象資料は200件までです。専用の出力フォルダを選んでください")
    print(f"対象: {len(files)}件。Markdown/テキストのみ。既存の他資料は削除しません。")
    if not args.apply:
        print("--applyで差分取り込みします。原本内の秘密情報は対象外にしてください。")
        return
    access = getpass.getpass("所有者の有効なaccess token（非表示）: ")

    last_request_at = 0.0
    def api(path, value=None):
        nonlocal last_request_at
        delay = 0.25 - (time.monotonic() - last_request_at)
        if delay > 0:
            time.sleep(delay)
        last_request_at = time.monotonic()
        request = Request(args.api_url.rstrip("/") + path, method="PUT" if value else "GET",
                          headers={"Authorization": "Bearer " + access, "Content-Type": "application/json"},
                          data=json.dumps(value, ensure_ascii=False).encode() if value else None)
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    existing = []
    path = "/v1/documents"
    while path:
        result = api(path)
        existing.extend(result["items"])
        path = "/v1/documents?cursor=" + quote(result["cursor"]) if result.get("cursor") else None
    by_path = {item["sourcePath"]: item for item in existing}
    if len(existing) + sum(name not in by_path for name, _ in files) > 200:
        raise SystemExit("既存資料と合わせて200件を超えます")
    updated = 0
    for name, content in files:
        current = by_path.get(name)
        if current and current["sha256"] == hashlib.sha256(content.encode()).hexdigest():
            continue
        identity = current["id"] if current else str(uuid.uuid4())
        api("/v1/documents/" + identity, {"title": Path(name).name, "sourcePath": name, "content": content, "revision": current["revision"] if current else 0})
        updated += 1
    print(f"{updated}件を反映しました。原本から消した資料は管理ページから明示的に参照解除してください。")


if __name__ == "__main__":
    main()
