"""検証済み設定をMacのユーザーLaunchAgentへ登録する。通常はplan、--applyで登録。"""
import argparse
import json
import os
import plistlib
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--python', type=Path, default=Path(sys.executable))
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    config = args.config.resolve(strict=True)
    interpreter = args.python.absolute()
    if not interpreter.is_file():
        raise SystemExit('Pythonの実行ファイルがありません')
    runner = Path(__file__).with_name('notes_daemon.py').resolve()
    # 設定と全資料を検証してから登録する。認証やクラウド変更は行わない。
    from notes_daemon import run
    settings = json.loads(config.read_text())
    if not settings.get('agentExecutable'):
        run(settings, config.with_name('notes-state.json'))
    elif not config.with_name('notes-folder.bookmark').exists():
        raise SystemExit('先に専用ヘルパーで原本フォルダを選択してください')
    label = 'jp.secondbrain.notes-sync'
    program = [settings['agentExecutable'], '--run', str(config)] if settings.get('agentExecutable') else [str(interpreter), str(runner), '--config', str(config), '--apply']
    destination = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
    value = {'Label': label, 'ProgramArguments': program,
        'StartInterval': 900, 'RunAtLoad': True, 'ProcessType': 'Background',
        'StandardOutPath': str(config.with_name('notes-sync.log')), 'StandardErrorPath': str(config.with_name('notes-sync-error.log')),
        'WorkingDirectory': str(runner.parent), 'EnvironmentVariables': {'PATH': '/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin', 'AWS_PAGER': ''}}
    print('15分ごとに変更を確認します。Mac停止中・未ログイン中は実行しません。')
    if not args.apply:
        print('登録はしていません。--applyでユーザーLaunchAgentへ登録します。')
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = f'gui/{os.getuid()}'
    if destination.exists():
        subprocess.run(['launchctl', 'bootout', target, str(destination)], capture_output=True)
    destination.write_bytes(plistlib.dumps(value))
    destination.chmod(0o600)
    subprocess.run(['launchctl', 'bootstrap', target, str(destination)], check=True)
    print('ユーザーLaunchAgentへ登録しました。ログに本文や認証情報は記録しません。')


if __name__ == '__main__':
    main()
