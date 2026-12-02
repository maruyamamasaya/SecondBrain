# Webダイアログの終了操作と編集保護

- Project Context MATCH。本番反映までユーザーが明示依頼。CURRENT／コード配置／検証・運用手順と直前の本番調査を確認。
- dialog-dismiss.jsを追加し4種類のdialog（5導線）に背景クリック終了を設定。pointerdownとclickの両方が背景の場合だけ閉じ、内容・余白やドラッグでは閉じない。
- AI編集／新規作成はスナップショット比較、未保存の破棄確認、キャンセル時の保持を使用。閉じる・Esc・背景で同じ終了保護を通る。保存・削除処理中は終了禁止。入力も処理中は保護。
- プロフィール編集／切り替えにも同じ破棄確認を追加。新規プロフィールの名前／@IDと選択アイコンも検知。busy時は全終了導線を抑止し、入力を無効化して元のdisabled状態を復元。保存成功で基準更新、失敗で入力と未保存状態を保持。
- 本番app.jsには別作業のフォーム単位制御等が未配布のため、本番の既存runへAI編集の保護だけを追加。その他の未配布改善は混ぜない。

## 検証

- ローカルWeb88件成功。配布候補13件成功（プロフィール9、背景2、本番AI保護2）。JS構文とgit diff --check成功。
- 本番Chromeでプロフィール編集／切り替え、AI／フォロー一覧、AI編集／新規、投稿詳細が背景で閉じることを確認。
- プロフィール編集・AI編集で背景クリック時の破棄確認とキャンセル後の入力保持を確認。仮入力は元に戻して終了し、保存・人物追加・フォロー変更はしていない。AI編集のEsc終了も確認。
- 保存待ち・失敗時の終了防止は自動テストで確認。本番の実保存は未実施。
- Chromeで別タブが前面になったため確認ダイアログ操作が一度タイムアウト。検証タブへ戻しキャンセルして継続した。

## 本番反映

- 退避・配布候補: `/private/tmp/secondbrain-dialog-release`。index.html、app.js、user-profiles.js、dialog-dismiss.jsの4ファイルだけを更新。API／Worker／CSSには変更なし。
- 初回配布後、別作業の本番配布がAI保護とHTMLを上書きしたことをSHA照合で検出。最新の起動改善（workspaceBootstrapping）等を保持して組み直し、13件を再検証して再配布。
- 最終invalidation: `I3DKIXBYE2HAK82KBSATTNK8JW` Completed。4ファイルのCloudFront配信一致を確認。SHAは退避先verified-sha.json。
- 検証画像: `/private/tmp/secondbrain-dialog-release/editor-verification.jpg`。
- iOS／Simulator／XCTestは未使用。テスト端末作成0／削除0。XCTestDevices容量は今回は未計測。
