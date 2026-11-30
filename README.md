# pr-figure-artifact-sample

AIが作ったHTMLの図をGitHub ActionsのArtifact（zipなし）に置き、PRコメントにリンクを貼るサンプル。

参考: [PR の概要や動作確認結果を HTML で共有するのに、zip 不要の GitHub Actions Artifact がちょうどよかった](https://zenn.dev/she_techblog/articles/github-actions-artifact-no-zip)

## 使い方

Claude Codeで `/publish-figure <PR番号>` を実行する。更新時も同じ。

手元のHTMLを直接送る場合（`figure` 以外のHTMLも可）:

```sh
gh workflow run publish-html.yml -f pr=<PR番号> -f html="$(gzip -9c figure.html | base64 | tr -d '\n')"
```

## 動き

| タイミング | 処理 |
|---|---|
| 作成・更新 | アップロード（期限30日）→ PRコメントのリンクを差し替え → 古いArtifactを削除 |
| クローズ（マージを含む） | Artifactをすべて削除 → PRコメントを「クローズ済みのため削除」に更新（確認用に削除前のリンクを残す） |
| 再オープン | 何もしない（必要なら図を送り直す） |

## 制約

- 入力は全体で65,535文字まで（圧縮・base64後）
- Artifactを見るにはGitHubへのログインが必要。privateリポジトリではread権限も必要
- 共有するのはPRコメントのURL。開いた後に転送される長いURLは、期限内ならログインなしでも見られるため共有しない
- クローズ時の削除には `pull_request_target` を使う。書き込み権限を持つため、このworkflowでPRのコードをcheckout・実行しない
