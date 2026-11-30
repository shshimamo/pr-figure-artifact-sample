---
name: publish-figure
description: PRの図をHTMLで作り、GitHub ActionsのArtifactに置いてPRコメントにリンクを貼る。ユーザーが「PRに図を貼って」「PRの図を更新して」と頼んだときに使う。頼まれていないときは使わない。
---

# publish-figure スキル

引数: PR番号（省略時は `gh pr view --json number --jq .number` で今のブランチのPRを使う）

1. `gh pr view <PR番号>` と `gh pr diff <PR番号>`、これまでの会話から、変更の内容と理由を把握する
2. `figure` スキルの「図の作り方」に沿って、SVGで図を描いたHTMLを書く
   - `figure` スキルからは「図の作り方」だけを使う。Artifactツールでの公開、`mo` での表示、PR本文の編集はしない
   - 保存先: `~/.claude-plugins/figure/<リポジトリ名>/pr-<PR番号>.html`（更新時は上書き）
   - `<!doctype html>` と `<meta charset="utf-8">` から始まる完全なHTMLにする
   - CSS・JS・画像はすべて1ファイルに埋め込み、外部ファイルを読み込まない
   - 秘密情報を入れない
3. サイズを確認する。60,000文字を超えたら、送らずにHTMLを小さくする（workflowの入力は全体で65,535文字まで）

   ```sh
   gzip -9c <HTMLファイル> | base64 | tr -d '\n' | wc -c
   ```

4. 送信する。更新時も同じコマンドを使う（リンクの差し替えと古いArtifactの削除はworkflowが行う）

   ```sh
   gh workflow run publish-html.yml -f pr=<PR番号> -f html="$(gzip -9c <HTMLファイル> | base64 | tr -d '\n')"
   ```

5. `gh run list --workflow publish-html.yml --event workflow_dispatch --limit 5` で、タイトルのPR番号と開始時刻から今回の実行を探し、`gh run watch <run ID> --exit-status` で完了を待つ
6. 返信は、図の要点1〜2行とPRのURLだけにする。失敗したら `gh run view <run ID> --log-failed` で原因を確認して伝える
