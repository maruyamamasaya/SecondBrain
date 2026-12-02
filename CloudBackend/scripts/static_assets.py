"""同梱画像を内容SHA付きURLへ展開する。AWS接続なしで配布候補を生成する。"""
import argparse
import hashlib
import json
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

IMAGE_SUFFIXES = {'.svg', '.png', '.jpg', '.jpeg', '.webp', '.gif', '.ico', '.avif'}
TEXT_SUFFIXES = {'.html', '.css', '.js'}


def asset_cache_control(path):
    if path.suffix.lower() not in IMAGE_SUFFIXES:
        return 'no-store'
    if 'static-images' in path.parts:
        return 'public, max-age=31536000, immutable'
    return 'public, max-age=86400'


def prepare_static_assets(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError('生成先は入力フォルダと重ならない場所を指定してください')
    files = sorted(p for p in source.rglob('*') if p.is_file() and 'static-images' not in p.relative_to(source).parts)
    urls = {}
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            urls[path.relative_to(source).as_posix()] = f'static-images/{digest}/{path.name}'
    for path in files:
        name = path.relative_to(source).as_posix()
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() in TEXT_SUFFIXES and name != 'static-assets.js':
            def version_url(value):
                try:
                    parts = urlsplit(value)
                except ValueError:
                    return value
                if parts.scheme or parts.netloc or not parts.path or parts.path.startswith('/'):
                    return value
                key = posixpath.normpath(posixpath.join(posixpath.dirname(name), parts.path))
                if key not in urls:
                    return value
                relative = posixpath.relpath(urls[key], posixpath.dirname(name) or '.')
                return urlunsplit(('', '', relative, parts.query, parts.fragment))

            text = path.read_text()
            text = re.sub(r'''(["'])([^"'\r\n]+)\1''', lambda m: m[1] + version_url(m[2]) + m[1], text)
            text = re.sub(r'url\(\s*([^\s\'"()]+)\s*\)', lambda m: 'url(' + version_url(m[1]) + ')', text)
            target.write_text(text)
        else:
            shutil.copyfile(path, target)
        if name in urls:
            versioned = destination / urls[name]
            versioned.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, versioned)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / 'static-assets.js').write_text(
        '/* static_assets.pyが画像内容から自動生成。 */\n'
        "window.SecondBrainStaticAssets = (() => { const urls = Object.freeze("
        + json.dumps(urls, ensure_ascii=False, sort_keys=True)
        + "); return Object.freeze({url: path => Object.prototype.hasOwnProperty.call(urls, path) ? urls[path] : path}); })();\n")
    return urls


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    print('内容SHA付き画像URLを生成:', len(prepare_static_assets(args.source, args.destination)), '件')
