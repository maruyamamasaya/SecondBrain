"""選択フォルダだけを読むMacヘルパーを、除外済み.localへビルドする。"""
import plistlib
import subprocess
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    app = root / '.local/NotesSync.app'
    contents = app / 'Contents'
    binary = contents / 'MacOS/NotesSync'
    binary.parent.mkdir(parents=True, exist_ok=True)
    (contents / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'NotesSync', 'CFBundleIdentifier': 'jp.secondbrain.notes-agent',
        'CFBundleName': 'SecondBrain 資料同期', 'CFBundlePackageType': 'APPL', 'CFBundleVersion': '1', 'LSUIElement': True,
        'NSDocumentsFolderUsageDescription': '選択した開発メモをSecondBrainのAWSへ差分同期します。'}))
    subprocess.run(['swiftc', str(root / 'scripts/notes_agent.swift'), '-o', str(binary)], check=True)
    subprocess.run(['codesign', '--force', '--sign', '-', '--identifier', 'jp.secondbrain.notes-agent', str(app)], check=True)
    print(app)


if __name__ == '__main__':
    main()
