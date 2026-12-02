"""認証済み管理APIでアイコンだけ移行。既定はpreview、apply前に設定JSONを退避する。"""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-url', required=True)
    parser.add_argument('--token-file', required=True, type=Path, help='所有者の管理access tokenを格納したファイル。値はログに出さない')
    parser.add_argument('--backup', type=Path, help='apply時に必須。新規の非公開JSON退避先（既存ファイルには上書きしない）')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    parsed = urlparse(args.api_url)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password or parsed.query or parsed.fragment:
        parser.error('既存管理APIのHTTPS URLを指定してください')
    if args.apply and args.backup is None:
        parser.error('apply前の設定退避先を--backupで指定してください')
    token = args.token_file.read_text().strip()
    if not token or any(c.isspace() for c in token):
        parser.error('tokenファイルを確認してください')

    def api(path, value=None):
        request = Request(args.api_url.rstrip('/') + path, data=None if value is None else json.dumps(value).encode(),
                          headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
                          method='GET' if value is None else 'POST')
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    actors = api('/v1/personas?assets=1')['items']
    ids = [p['id'] for p in actors]
    previews = []
    for offset in range(0, len(ids), 10):
        previews.extend(api('/v1/persona-assets/migrate', {'ids': ids[offset:offset+10], 'apply': False})['items'])
    selected = [p['id'] for p in previews if p['needsMigration']]
    print(json.dumps({'personas': len(ids), 'iconsToMigrate': len(selected), 'apply': args.apply}, ensure_ascii=False))
    if not args.apply or not selected:
        return
    # JSON export hydrates original JPEG bytes; preserve a recoverable copy before removing inline storage.
    backup = api('/v1/persona-settings/export')
    descriptor = os.open(args.backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'w') as output:
        json.dump(backup, output, ensure_ascii=False)
        output.flush(); os.fsync(output.fileno())
    for offset in range(0, len(selected), 10):
        result = api('/v1/persona-assets/migrate', {'ids': selected[offset:offset+10], 'apply': True})
        print(json.dumps({'batch': offset // 10 + 1, 'checked': len(result['items'])}))
    print('移行完了。原本の退避JSONを保持し、旧クライアント・管理画面の表示を確認してください。')


if __name__ == '__main__':
    main()
