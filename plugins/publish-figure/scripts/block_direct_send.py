"""図を直接送るコマンドを止め、publish.pyの使い方を案内するhook。"""
import json
import re
import sys
from pathlib import Path

# 止めるコマンド（文字だけで判断するため、workflowのIDを使う場合などは止められない）
# - gh workflow run publish-html.yml（名前の "Publish HTML" でも同じ）
# - gh api .../publish-html.yml/dispatches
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
