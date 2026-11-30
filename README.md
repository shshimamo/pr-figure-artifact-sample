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
| 作成・更新 | アップロード（期限30日）→ コメントのリンクを差し替え → 古いArtifactを削除 |
| クローズ（PRのマージを含む） | そのPR・IssueのArtifactをすべて削除（コメントとリンクはそのまま残す） |
| 再オープン | 何もしない（必要なら図を送り直す） |

## 制約

- 入力は全体で65,535文字まで（圧縮・base64後）
- Artifactを見るにはGitHubへのログインが必要。privateリポジトリではread権限も必要
- 共有するのはPR・IssueのコメントにあるURL。開いた後に転送される長いURLは、期限内ならログインなしでも見られるため共有しない
- PRのクローズ時の削除には `pull_request_target` を使う。書き込み権限を持つため、このworkflowでPRのコードをcheckout・実行しない

## ライセンス表示

スキルの「図の作り方」は [figure-docs](https://github.com/u-ichi/agent-plugins/tree/main/plugins/figure-docs)（MIT License, Copyright (c) 2026 u-ichi）を元にしている。[ライセンス全文](.claude/skills/publish-figure/LICENSES/figure-docs.txt)
