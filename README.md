# pr-figure-artifact-sample

AIが作ったHTMLの図をGitHub ActionsのArtifact（zipなし）に置き、PR・Issueのコメントにリンクを貼るサンプル。

参考: [PR の概要や動作確認結果を HTML で共有するのに、zip 不要の GitHub Actions Artifact がちょうどよかった](https://zenn.dev/she_techblog/articles/github-actions-artifact-no-zip)

## 準備

1. [GitHub CLI](https://cli.github.com/)（`gh`）でログインする。リポジトリへの書き込み権限が必要
2. Python 3.9以上と、[gitleaks v8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) をインストールする。Claude Codeは2.1.295以上を使う（hookのエラー時にも止めるため）
3. プラグインを入れる。ユーザー全体で有効になり、どのフォルダで開いてもhookが動く

   ```sh
   claude plugin marketplace add shshimamo/pr-figure-artifact-sample
   claude plugin install publish-figure@pr-figure-artifact-sample --scope user
   ```

hookは、Claude Codeが `gh` を使うコマンドを実行する前に動く（ほかのリポジトリでも同じ）。`python3` を起動できないなど、hookがエラーになると、図と関係ない `gh` のコマンドも止まる。

## 使い方

図を付けるリポジトリでClaude Codeを開き、`/publish-figure:publish-figure <PRまたはIssueの番号>` を実行する。更新時も同じ。送る前にHTMLの中身を確認する。

- 手順と図の作り方は [publish-figureスキル](plugins/publish-figure/skills/publish-figure/SKILL.md) にある。ほかのスキルは不要
- 作ったHTMLは `.figures/` に保存する（このリポジトリではGitの管理対象外。ほかのリポジトリで使うときは `.gitignore` に追加する）

手元のHTMLを送る場合:

```sh
python3 plugins/publish-figure/scripts/publish.py <owner/repo> <PRまたはIssueの番号> figure.html
```

## 機密情報のチェック

| 段階 | 内容 |
|---|---|
| 送信前（`publish.py`） | ルール、AIの順にチェックする。問題が見つかったとき、またはチェックできないとき（AIのエラーや時間切れを含む）は送らない |
| Claude Codeのhook | `publish.py` を使わず、`gh workflow run` などで直接送るコマンドを止める |
| アップロード前（Actions） | workflowのstepで、もう一度チェックする（AIと `check.py` は使わない）。ルールは、デフォルトブランチの `.github/gitleaks.toml` を使う。問題があれば公開せず、今ある図とリンクを残す |

- トークンやAPIキーは、gitleaksの標準ルールで調べる
- メールアドレス、電話番号、郵便番号は、[gitleaks.toml](plugins/publish-figure/scripts/gitleaks.toml) のルールで調べる。ルールの追加や除外もこのファイルで行い、Actions用の [.github/gitleaks.toml](.github/gitleaks.toml) も同じ内容にする
- HTMLの変換方法を変えるときは、`check.py` と `publish-html.yml` の両方を直す
- 氏名や社内情報などは、送信前にAI（`claude -p`）で調べる。HTMLはClaudeに送られ、利用量もかかる
- 画像など、中の文字を調べられない埋め込みはエラーにする
- 見つけた値は表示せず、ルール名（AIの場合は種類）と場所だけを表示する

主にうっかり漏らすのを防ぐための仕組みで、次のものは防げない。

- AIが見落とした氏名や社内情報。送る前に人も確認する
- JSで組み立てた文字など、わざと隠したもの
- ターミナルや、hookで見つけられない書き方での直接送信。公開はActionsで止められても、HTMLはGitHubに届いている
- 書き込み権限がある人が、チェックを外したworkflowを別のブランチで実行すること

本物のトークンなどを送ったときは、Actionsで止まっても漏れたものとして扱い、すぐに無効化して再発行する。

## 動き

| タイミング | 処理 |
|---|---|
| 作成・更新 | 機密情報をチェック → アップロード（期限7日）→ コメントのリンクを差し替え → 古いArtifactを削除 |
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
