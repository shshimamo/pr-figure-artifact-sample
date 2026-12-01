"""ルールとAIでHTMLをチェックし、どちらも問題がなければworkflowに送る。

使い方: python3 publish.py <owner/repo> <PRまたはIssueの番号> <HTMLファイル>
"""
import base64
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

from ai_check import ai_check_or_exit
from check import check_or_exit

WORKFLOW = "publish-html.yml"
MAX_LENGTH = 60_000  # workflowの入力は全体で65,535文字まで


def send(repo, number, html):
    """workflowに送る。ブランチを指定しないので、デフォルトブランチのworkflowが動く。"""
    result = subprocess.run(
        ["gh", "workflow", "run", WORKFLOW, "--repo", repo, "--json"],
        # コマンドの引数から中身を見られないように、標準入力で渡す
        input=json.dumps({"number": number, "html": html}),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.exit(f"送信に失敗: {result.stderr.strip()}")


def main():
    # 1. リポジトリ、番号、HTMLファイルの指定を確認する
    if len(sys.argv) != 4:
        sys.exit("使い方: python3 publish.py <owner/repo> <PRまたはIssueの番号> <HTMLファイル>")
    repo, number, path = sys.argv[1:]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[1-9][0-9]*", number):
        sys.exit("リポジトリ（owner/repo）または番号の形式が違う")

    # 2. HTMLを1回だけ読む（チェックした内容をそのまま送るため）
    data = Path(path).read_bytes()

    # 3. ルールでチェックする（check.py）。問題があれば、ここで終わる
    check_or_exit(data)

    # 4. 圧縮して文字列に変え、送れるサイズか確認する（暗号化ではない）
    html = base64.b64encode(gzip.compress(data)).decode()
    if len(html) > MAX_LENGTH:
        sys.exit(f"サイズが大きいため中止: {len(html)}文字（上限 {MAX_LENGTH}文字）")

    # 5. AIでチェックする（ai_check.py）。問題があれば、ここで終わる
    #    ルールで見つかったトークンなどを渡さないように、3の後に行う
    ai_check_or_exit(data)

    # 6. workflowに送る
    send(repo, number, html)
    print(f"送信した: {repo} #{number}")


if __name__ == "__main__":
    main()
