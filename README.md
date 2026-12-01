# pr-figure-artifact-sample

AIが作ったHTMLの図をGitHub ActionsのArtifact（zipなし）に置き、PR・Issueのコメントにリンクを貼るサンプル。

参考: [PR の概要や動作確認結果を HTML で共有するのに、zip 不要の GitHub Actions Artifact がちょうどよかった](https://zenn.dev/she_techblog/articles/github-actions-artifact-no-zip)

## 使い方

このリポジトリでClaude Codeを開き、`/publish-figure <PRまたはIssueの番号>` を実行する。更新時も同じ。

- [GitHub CLI](https://cli.github.com/)（`gh`）でのログインと、リポジトリへの書き込み権限が必要
- 手順と図の作り方は [publish-figureスキル](.claude/skills/publish-figure/SKILL.md) にある。ほかのスキルは不要
- 作ったHTMLは `.figures/` に保存する（Gitの管理対象外）

手元のHTMLを直接送る場合:

```sh
gh workflow run publish-html.yml -f number=<PRまたはIssueの番号> -f html="$(gzip -9c figure.html | base64 | tr -d '\n')"
```

## 動き

| タイミング | 処理 |
|---|---|
| 作成・更新 | アップロード（期限7日）→ コメントのリンクを差し替え → 古いArtifactを削除 |
| クローズ（PRのマージを含む） | そのPR・IssueのArtifactをすべて削除（コメントとリンクはそのまま残す） |
| 再オープン | 何もしない（必要なら図を送り直す） |

## 制約

- 入力は全体で65,535文字まで（圧縮・base64後）
- Artifactを見るにはGitHubへのログインが必要。privateリポジトリではread権限も必要
- 共有するのはPR・IssueのコメントにあるURL。開いた後に転送される長いURLは、期限内ならログインなしでも見られるため共有しない
- 次の場合などは、クローズ時に削除されず、期限切れ（最長7日）で消える
  - コンフリクトしたままPRを閉じた（workflowが起動しない）
  - forkからのPRを閉じた（原則、トークンが読み取り専用のため削除できない）
  - 別のworkflowが `GITHUB_TOKEN` でPR・Issueを閉じた、またはPRをマージした（workflowが起動しない）
- 強い権限で動く `pull_request_target` は使わない
