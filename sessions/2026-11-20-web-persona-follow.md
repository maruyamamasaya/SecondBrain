# WebからのAIフォロー

- 要求は既存WebとiPhone連携としてMATCH。
- タイムライン、閲覧プロフィール、AI・フォロー一覧にフォロー／解除を追加。一覧は開く際にAWSを再取得し、フォロー中だけの表示にも対応。
- 管理owner/scope認証後のGET/PUT /v1/personas/{id}/followを既存app_routeへ委譲。PERSONA_FOLLOWSをiPhoneと共有。iPhoneは次回の状態取得で反映。
- 明示操作で保存。通信中は同一人物操作を抑止。失敗時は未確定の状態を表示へ反映しない。別端末との同時変更は最後の確定書込が有効。解除で自動生成休止、再フォローも既存上限・担当条件を維持。
- JS39件、backend71件成功。管理PUT→app GETの共用状態、別所有者拒否、不正型を検証。
- API本番zipを退避してservice.pyの委譲3行のみ追加し、RevisionId条件付きUpdateFunctionCodeで配布。他の未配布コード・Worker・権限・CloudFormation変更なし。LastUpdateStatus Successful、SHA照合。CloudFormationのApiCodeKeyは旧値のため、次回正式配布は本変更を含めて更新すること。
- 退避：/private/tmp/secondbrain-web-follow-20261120212023。静的3ファイル配布一致確認。実ユーザーのフォロー設定は検証用に変更していない。
- Simulator使用なし。
