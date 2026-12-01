"""HTMLをチェックし、問題がなければworkflowに送る。

使い方: python3 publish.py <owner/repo> <PRまたはIssueの番号> <HTMLファイル>
"""
import base64
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

from check import check_or_exit

WORKFLOW = "publish-html.yml"
MAX_LENGTH = 60_000  # workflowの入力は全体で65,535文字まで


def gh_api(*args, body=None):
    result = subprocess.run(["gh", "api", *args], input=body, capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"GitHub APIの呼び出しに失敗: {result.stderr.strip()}")
    return result.stdout.strip()


def main():
    if len(sys.argv) != 4:
        sys.exit("使い方: python3 publish.py <owner/repo> <PRまたはIssueの番号> <HTMLファイル>")
    repo, number, path = sys.argv[1:]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[1-9][0-9]*", number):
        sys.exit("リポジトリ（owner/repo）または番号の形式が違う")

    # 1回だけ読み、チェックした内容をそのまま送る
    data = Path(path).read_bytes()
    check_or_exit(data)

    html = base64.b64encode(gzip.compress(data)).decode()
    if len(html) > MAX_LENGTH:
        sys.exit(f"サイズが大きいため中止: {len(html)}文字（上限 {MAX_LENGTH}文字）")

    branch = gh_api(f"repos/{repo}", "--jq", ".default_branch")
    # コマンドの引数から中身を見られないように、標準入力で渡す
    body = json.dumps({"ref": branch, "inputs": {"number": number, "html": html}})
    gh_api("-X", "POST", f"repos/{repo}/actions/workflows/{WORKFLOW}/dispatches", "--input", "-", body=body)
    print(f"送信した: {repo} #{number}")


if __name__ == "__main__":
    main()
