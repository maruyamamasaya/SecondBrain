"""Macの資料を差分同期する。認証は既存profile→STS専用ロール、長期キーを新規作成しない。"""
import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

PREFIX = "mac-notes/"
MAX_FILES = 200
GRACE_SECONDS = 86400


def inventory(folder):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("同期元フォルダが利用できません")
    result = {}
    def unreadable(error):
        raise ValueError("読めないフォルダがあるため同期を停止しました")
    for root, dirs, files in os.walk(folder, followlinks=False, onerror=unreadable):
        root = Path(root)
        dirs[:] = [d for d in dirs if not d.startswith('.') and not (root / d).is_symlink()]
        for name in sorted(files):
            path = root / name
            if name.endswith('.icloud'):
                raise ValueError("iCloudに未ダウンロードの資料があります")
            if name.startswith('.') or path.is_symlink() or path.suffix.lower() not in ('.md', '.markdown', '.txt'):
                continue
            before = path.stat()
            if not 0 < before.st_size <= 150_000:
                raise ValueError("資料のサイズを確認してください")
            content = path.read_text(encoding='utf-8').strip()
            after = path.stat()
            if (before.st_mtime_ns, before.st_size) != (after.st_mtime_ns, after.st_size) or not content:
                raise ValueError("更新中または空の資料があります。次回再確認します")
            relative = path.relative_to(folder).as_posix()
            result[PREFIX + relative] = {"content": content, "sha256": hashlib.sha256(content.encode()).hexdigest(), "title": name}
    if not result or len(result) > MAX_FILES:
        raise ValueError("資料は1〜200件の専用フォルダを指定してください。空フォルダの削除同期は行いません")
    return result


def snapshot_inventory(config):
    snapshot = json.loads(Path(config['inventoryPath']).read_text())
    if snapshot.get('root') != config['folder'] or not isinstance(snapshot.get('files'), dict):
        raise ValueError('資料snapshotの同期元が一致しません')
    result = {}
    for relative, content in snapshot['files'].items():
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts or any(part.startswith('.') for part in path.parts) or path.suffix.lower() not in ('.md', '.markdown', '.txt'):
            raise ValueError('資料snapshotの相対パスが不正です')
        if not isinstance(content, str):
            raise ValueError('資料snapshotの本文形式が不正です')
        content = content.strip()
        if not content or len(content.encode()) > 150_000:
            raise ValueError('資料snapshotのサイズが不正です')
        result[PREFIX + relative] = {'content': content, 'sha256': hashlib.sha256(content.encode()).hexdigest(), 'title': path.name}
    if not 1 <= len(result) <= MAX_FILES:
        raise ValueError('資料snapshotの件数が不正です')
    return result


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False))
    temporary.chmod(0o600)
    temporary.replace(path)


def reconcile(files, state, api, now):
    remote = api('GET', '/v1/machine/documents')['items']
    by_path = {item['sourcePath']: item for item in remote}
    missing = state.get('missingSince', {})
    updated = deleted = 0
    for source, value in files.items():
        missing.pop(source, None)
        current = by_path.get(source)
        if current and current['sha256'] == value['sha256']:
            continue
        identity = current['id'] if current else str(uuid.uuid5(uuid.NAMESPACE_URL, source))
        api('PUT', '/v1/machine/documents/' + identity, {'sourcePath': source, 'title': value['title'], 'content': value['content'], 'revision': current['revision'] if current else 0})
        updated += 1
    stale = [item for item in remote if item['sourcePath'] not in files]
    # 同時に多数の消失を検出した場合は、iCloudの一時的な状態として止める。
    if len(stale) > max(5, len(remote) // 2):
        raise ValueError('多数の原本が見つからないため削除同期を停止しました')
    for item in stale:
        source = item['sourcePath']
        missing.setdefault(source, now)
        if now - missing[source] >= GRACE_SECONDS:
            api('DELETE', '/v1/machine/documents/' + item['id'], {'revision': item['revision']})
            missing.pop(source, None)
            deleted += 1
    return {**state, 'missingSince': missing, 'lastReconcile': now}, updated, deleted


def signed_api(config):
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    from botocore.credentials import Credentials
    # CLIのcredential_process/SSOなど既存の更新経路を利用。値はメモリ内だけ。
    completed = subprocess.run([config['awsCLI'], '--profile', config['sourceProfile'], '--region', config['region'],
        'sts', 'assume-role', '--role-arn', config['roleArn'], '--role-session-name', 'secondbrain-notes', '--duration-seconds', '900', '--output', 'json'], capture_output=True, text=True)
    if completed.returncode:
        raise ValueError('AWS認証を更新できません。既存profileを再ログインしてください')
    value = json.loads(completed.stdout)['Credentials']
    credentials = Credentials(value['AccessKeyId'], value['SecretAccessKey'], value['SessionToken'])
    previous = 0.0
    def api(method, path, body=None):
        nonlocal previous
        delay = .3 - (time.monotonic() - previous)
        if delay > 0:
            time.sleep(delay)
        previous = time.monotonic()
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        url = config['apiUrl'].rstrip('/') + path
        req = AWSRequest(method=method, url=url, data=data, headers={'Content-Type': 'application/json'})
        SigV4Auth(credentials, 'execute-api', config['region']).add_auth(req)
        with urlopen(Request(url, method=method, data=data, headers=dict(req.headers)), timeout=30) as response:
            return json.load(response)
    return api


def oauth_api(config):
    from notes_login import exchange, keychain
    try:
        access = exchange(config, {'grant_type': 'refresh_token', 'refresh_token': keychain(config, 'get')})
    except Exception:
        raise ValueError('Macの資料同期用ログインが必要です。notes_login.pyを実行してください') from None
    previous = 0.0
    def api(method, path, body=None):
        nonlocal previous
        delay = .3 - (time.monotonic() - previous)
        if delay > 0:
            time.sleep(delay)
        previous = time.monotonic()
        path = path.replace('/v1/machine/', '/v1/notes/', 1)
        data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
        request = Request(config['apiUrl'].rstrip('/') + path, method=method, data=data,
            headers={'Authorization': 'Bearer ' + access, 'Content-Type': 'application/json'})
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    return api


def run(config, state_path, apply=False):
    endpoint = urlparse(config['apiUrl'])
    if endpoint.scheme != 'https' or not endpoint.hostname or not endpoint.hostname.endswith('.execute-api.' + config['region'] + '.amazonaws.com') or endpoint.path not in ('', '/'):
        raise ValueError('構築済みAPIのURLだけを指定してください')
    folder = Path(config['folder']).expanduser()
    files = snapshot_inventory(config) if config.get('inventoryPath') else inventory(folder)
    fingerprint = hashlib.sha256(json.dumps({p: v['sha256'] for p, v in sorted(files.items())}, sort_keys=True).encode()).hexdigest()
    if not apply:
        print(f'対象{len(files)}件。変更の適用はしていません。')
        return
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    if state.get('folder') not in (None, str(folder)):
        raise ValueError('同期元の変更は既存の状態と分けて設定してください')
    now = int(time.time())
    if state.get('fingerprint') == fingerprint and not state.get('missingSince') and now - state.get('lastReconcile', 0) < 86400:
        print('変更なし。AWSへの呼び出しは省略しました。')
        return 'unchanged'
    state, updated, deleted = reconcile(files, state, oauth_api(config) if config.get('authMode') == 'oauth' else signed_api(config), now)
    atomic_json(state_path, {**state, 'folder': str(folder), 'fingerprint': fingerprint})
    print(f'同期完了: {updated}件更新、{deleted}件参照解除。')
    return 'synced'


# 明示的に指定された隔離用ファイルだけに記録する。既存の同期状態とは混ぜない。
SIGNAL_TIMES = ('attemptStartedAt', 'attemptFinishedAt',
                'lastLocalCheckSucceededAt', 'lastCloudReconcileSucceededAt')


def run_observed(config, state_path, signal_path, clock=time.time):
    """opt-inのローカル信号。例外本文・資料・設定は保存しない。"""
    previous = {}
    if signal_path.exists():
        try:
            previous = json.loads(signal_path.read_text())
        except (ValueError, OSError):
            pass
    if not isinstance(previous, dict) or previous.get('schemaVersion') != 1:
        previous = {}
    signal = {'schemaVersion': 1, 'status': 'running'}
    for key in SIGNAL_TIMES:
        value = previous.get(key)
        signal[key] = value if type(value) is int and value >= 0 else None
    signal['attemptStartedAt'] = int(clock())
    signal['attemptFinishedAt'] = None
    atomic_json(signal_path, signal)
    try:
        outcome = run(config, state_path, apply=True)
        if outcome not in ('unchanged', 'synced'):
            raise RuntimeError('同期結果が未確定です')
    except Exception:
        signal.update(status='failed', attemptFinishedAt=int(clock()))
        atomic_json(signal_path, signal)
        raise
    finished = int(clock())
    signal.update(status=outcome, attemptFinishedAt=finished,
                  lastLocalCheckSucceededAt=finished)
    if outcome == 'synced':
        signal['lastCloudReconcileSucceededAt'] = finished
    atomic_json(signal_path, signal)
    return outcome


def signal_for_monitor(signal, *, expected, expected_since):
    """現在の稼働期待は呼出側が観測する。古さから障害を推測しない。"""
    result = {'status': 'unknown', **{key: None for key in SIGNAL_TIMES}}
    if expected is False:
        result['status'] = 'not_expected'
        return result
    if expected is not True or type(expected_since) is not int:
        return result
    if not isinstance(signal, dict) or signal.get('schemaVersion') != 1:
        return result
    started = signal.get('attemptStartedAt')
    if type(started) is not int or started < expected_since:
        return result
    status = signal.get('status')
    finished = signal.get('attemptFinishedAt')
    if status not in ('running', 'unchanged', 'synced', 'failed'):
        return result
    if status != 'running' and (type(finished) is not int or finished < started):
        return result
    result['status'] = status
    for key in SIGNAL_TIMES:
        value = signal.get(key)
        if type(value) is int and value >= 0:
            result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--status-path', type=Path, help='任意のローカル状態信号（--apply時のみ）')
    args = parser.parse_args()
    state = args.config.with_name('notes-state.json')
    with args.config.with_name('notes-sync.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        try:
            config = json.loads(args.config.read_text())
            if args.apply and args.status_path:
                if args.status_path.resolve() in (state.resolve(), args.config.resolve()):
                    raise ValueError('状態信号は設定・同期状態と別のファイルにしてください')
                run_observed(config, state, args.status_path)
            else:
                run(config, state, args.apply)
        except Exception as exc:
            # credential・本文・外部応答はログに書かない。
            print('同期できませんでした: ' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
            raise SystemExit(1)


if __name__ == '__main__':
    main()
