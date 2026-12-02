"""Macの資料同期に一度ログインする。パスワードやMFAはブラウザで本人が入力する。"""
import argparse
import base64
import hashlib
import json
import secrets
import subprocess
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

CALLBACK = 'http://localhost:8765/callback'


def keychain(config, operation, value=None):
    result = subprocess.run([config['keychainHelper'], operation, config['clientId']], input=value, capture_output=True, text=True)
    if result.returncode:
        raise ValueError('MacのKeychainを利用できません。専用ログインをやり直してください')
    return result.stdout


def exchange(config, fields):
    request = Request(config['loginDomain'] + '/oauth2/token', method='POST',
        data=urlencode({'client_id': config['clientId'], **fields}).encode(), headers={'Content-Type': 'application/x-www-form-urlencoded'})
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get('refresh_token'):
        keychain(config, 'save', result['refresh_token'])
    return result['access_token']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--logout', action='store_true')
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    parsed = urlparse(config['loginDomain'])
    if parsed.scheme != 'https' or not parsed.hostname or not parsed.hostname.endswith('.auth.ap-northeast-1.amazoncognito.com') or parsed.path not in ('', '/'):
        raise SystemExit('構築済みCognitoのURLを指定してください')
    if args.logout:
        refresh = keychain(config, 'get')
        keychain(config, 'delete')
        request = Request(config['loginDomain'] + '/oauth2/revoke', method='POST',
            data=urlencode({'client_id': config['clientId'], 'token': refresh}).encode(), headers={'Content-Type': 'application/x-www-form-urlencoded'})
        with urlopen(request, timeout=30):
            pass
        print('専用ログインを解除しました。LaunchAgentも停止してください。')
        return
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    outcome = {}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # callbackのcodeをログへ出さない。
        def do_GET(self):
            parsed = urlparse(self.path)
            values = parse_qs(parsed.query)
            valid = parsed.path == '/callback' and values.get('state') == [state] and len(values.get('code', [])) == 1
            self.send_response(200 if valid else 400)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(('認証を受け付けました。この画面を閉じてCodexへ戻ってください。' if valid else '認証を確認できませんでした。').encode())
            if valid:
                outcome['code'] = values['code'][0]
    # localhostだけで待ち受け、ランダムstateとPKCEで別プロセスからの差し替えを防ぐ。
    with HTTPServer(('127.0.0.1', 8765), Handler) as server:
        server.timeout = 1
        url = config['loginDomain'] + '/oauth2/authorize?' + urlencode({'client_id': config['clientId'], 'response_type': 'code',
            'redirect_uri': CALLBACK, 'scope': 'openid secondbrain/notes', 'state': state, 'code_challenge': challenge, 'code_challenge_method': 'S256'})
        webbrowser.open(url)
        print('ブラウザで本人ログインとMFAを完了してください。パスワード・コードはここへ入力しないでください。', flush=True)
        deadline = time.monotonic() + 600
        while 'code' not in outcome and time.monotonic() < deadline:
            server.handle_request()
    if 'code' not in outcome:
        raise SystemExit('ログイン待ちを終了しました。認証情報は保存していません。')
    try:
        exchange(config, {'grant_type': 'authorization_code', 'code': outcome['code'], 'redirect_uri': CALLBACK, 'code_verifier': verifier})
    except Exception:
        raise SystemExit('認証またはKeychain保存に失敗しました。再実行してください。') from None
    print('Macの資料同期用ログインをKeychainへ保存しました。APIキーやAWS認証情報は保存していません。')


if __name__ == '__main__':
    main()
