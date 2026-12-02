# 0021: 正本の起動準備を背景で完了してから通常画面を開く

日付: 2026-11-20。状態: 採用。

## 背景

App initでpending restoreを適用し、ThoughtStore initでRepository生成・移行・検査・初期backup・タイムラインと付随情報の取得を同期実行していた。データ量に応じて最初の画面描画を遅らせる。本人から、データ保全を維持した背景化の依頼があった。

## 判断

通常起動は軽いStoreと準備画面から始め、1つの共有detached Taskがrestore→正本open／migration／health check／基準backup→既存のAIタグbackfill→最初の投稿・付随情報・人物・振り返り等を準備する。MainActorで全snapshotを反映してからreadyにし、通常タブと同期・生成・通知route解決を開始する。Background App Refreshにも同じ準備待ちを適用する。

起動要求が重なっても別のrestore／openを開始しない。画面task取消やscene変更ではrestore／migrationを途中取消ししない。失敗時は通常画面へ進まず、データ保全の案内と明示再試行を提供する。空DB／Memory storeへのfallbackは使わない。移行・整合検査・バックアップを省略して速度を上げる方法も採らない。

## 復元の保全

前回の退避が残っている場合は、markerがなくても自動削除せず確認のため停止する。元DBの退避に失敗しただけで正本を削除しない。確定前の失敗では候補をpendingへ戻し、元DB／WAL／SHMを戻す。markerの除去で復元を確定し、その後の掃除失敗では設置済みDBを巻き戻さない。残留退避の整理は自動で行わない。これは途中失敗・中断で正本と唯一の退避を同時に失わないためである。

## 互換性と検証

明示的にRepositoryを注入する隔離UI fixtureは従来の同期setupを維持し、通常起動の時間測定や準備画面の試験とは区別する。旧GitHub派生cacheと外部backup先bookmark確認も背景化するが、正本の復旧保証とは別に扱う。

ThoughtDatabaseStartupTestsと既存migration／backup試験で順序・失敗時の保持を確認する。schema v31／v32への並行追加に合わせて、旧schemaを模すfixtureは新tableを残さず構成する。実機のscene・中断・通知・冷起動時間はPERF-QA-10に残す。
