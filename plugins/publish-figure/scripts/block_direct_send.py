"""publish.py を使わずに図を送るコマンドを止める PreToolUse hook。

うっかり防止用。コマンドの書き方を変えれば避けられる。
"""
import json
import re
import sys
from pathlib import Path

DIRECT_SEND = re.compile(
    r"workflow\s+run\b.*publish[-\s]html|publish-html(\.yml)?/dispatches",
    re.IGNORECASE | re.DOTALL,
)


def main():
    command = json.load(sys.stdin)["tool_input"]["command"]
    # 引用符や行の継続で、途中が分かれていても見つける
    command = re.sub(r"\\\n|[\"']", "", command)
    if DIRECT_SEND.search(command):
        publish = Path(__file__).resolve().with_name("publish.py")
        print(
            "図を直接送らないこと。HTMLの中身をユーザーに確認してもらい、了承を得てから次を実行する:\n"
            f'python3 "{publish}" <owner/repo> <番号> <HTMLファイル>',
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        # 終了コード1ではコマンドが止まらないため、2にする
        print(f"送信コマンドを確認できない: {type(e).__name__}", file=sys.stderr)
        sys.exit(2)
