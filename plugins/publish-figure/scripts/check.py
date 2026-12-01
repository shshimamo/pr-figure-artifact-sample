"""HTMLに機密情報が含まれていないか調べる。

使い方: python3 check.py <HTMLファイル>
問題がなければ終了コード0。見つかったとき、または調べられないときは0以外。
ログから漏れないように、見つけた値は表示しない。
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

# 使えるgitleaksのバージョン（MIN以上、MAX未満）
GITLEAKS_MIN = (8, 30, 1)
GITLEAKS_MAX = (9, 0, 0)
GITLEAKS_RANGE = "8.30.1以上、9.0.0未満"
GITLEAKS_CONFIG = Path(__file__).resolve().with_name("gitleaks.toml")
LEAKS_FOUND = 10  # gitleaksのエラー（1）と区別する
# gitleaksは、先頭などの文字からPDFやZIPだと判断すると、中身を調べない。
# 調べるときだけ先頭に空白を入れ、判断に使う文字の位置をずらす
PADDING = " " * 40_000

# 途中にあっても、前後の文字をつなげるタグ
INLINE_TAGS = set("a b code em font i mark s small span strong sub sup tspan u wbr".split())
# 中の文字を調べられないタグ
EMBED_TAGS = set("audio embed feimage iframe image img object picture video".split())
DATA_URI = re.compile(r"data:\s*[a-z]+/", re.IGNORECASE)


class CheckError(Exception):
    """チェックできない。メッセージにHTMLの中身を入れないこと。"""


class TextExtractor(HTMLParser):
    """HTMLから文字を取り出し、画像などのタグも記録する。"""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.embeds = set()

    def handle_starttag(self, tag, attrs):
        if tag in EMBED_TAGS:
            self.embeds.add(tag)
        # <p>などは改行で区切り、<b>などは前後の文字をつなげる
        if tag not in INLINE_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag not in INLINE_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def normalize(text):
    """全角と半角などの違いをそろえ、見えない文字を除く。"""
    text = unicodedata.normalize("NFKC", text)
    return "".join(c for c in text if unicodedata.category(c) != "Cf")


def run_gitleaks(args, text=""):
    """gitleaksを実行する。textはファイルに保存せず、標準入力で渡す。"""
    try:
        # 空のフォルダで実行し、.gitleaksignoreや環境変数の影響を受けないようにする
        with tempfile.TemporaryDirectory() as cwd:
            return subprocess.run(
                ["gitleaks", *args],
                input=text.encode(),
                capture_output=True,
                cwd=cwd,
                env={"PATH": os.environ["PATH"]},
                timeout=60,
            )
    except FileNotFoundError:
        raise CheckError(f"gitleaks（{GITLEAKS_RANGE}）がインストールされていない") from None
    except subprocess.TimeoutExpired:
        raise CheckError("gitleaksが時間内に終わらない") from None


def check_gitleaks_version():
    result = run_gitleaks(["version"])
    output = result.stdout.decode(errors="replace").strip()
    # 「8.30.1」か「v8.30.1」の形だけを受け付ける（テスト版などは使わない）
    match = re.fullmatch(r"v?([0-9]+)\.([0-9]+)\.([0-9]+)", output)
    if result.returncode != 0 or not match:
        raise CheckError("gitleaksのバージョンを確認できない")
    # 8.30.10を8.30.9より新しいと判断できるように、数字で比べる
    version = tuple(int(n) for n in match.groups())
    if not GITLEAKS_MIN <= version < GITLEAKS_MAX:
        raise CheckError(f"gitleaks {GITLEAKS_RANGE}が必要（今は {output}）")


def scan(text):
    """gitleaksで見つけたルールIDと行番号を返す。"""
    result = run_gitleaks(
        [
            "stdin",
            "--config", str(GITLEAKS_CONFIG),
            "--exit-code", str(LEAKS_FOUND),
            "--ignore-gitleaks-allow",  # HTMLに「gitleaks:allow」と書かれていても調べる
            "--max-decode-depth", "3",  # base64などを元に戻して調べる（3回まで）
            "--redact=100",  # 見つけた値を隠す
            "--no-banner",
            "--log-level", "error",
            "--report-format", "json",
            "--report-path", "-",  # 結果をファイルに保存せず、標準出力で受け取る
        ],
        PADDING + text,
    )
    # 0は問題なし、LEAKS_FOUNDは検出。それ以外はチェックできていない
    if result.returncode not in (0, LEAKS_FOUND):
        raise CheckError(f"gitleaksがエラーになった（終了コード {result.returncode}）")
    try:
        findings = [(f["RuleID"], f["StartLine"]) for f in json.loads(result.stdout)]
    except (ValueError, KeyError, TypeError):
        raise CheckError("gitleaksの結果を読めない") from None
    if bool(findings) != (result.returncode == LEAKS_FOUND):
        raise CheckError("gitleaksの終了コードと結果が合わない")
    return findings


def check(data):
    """見つかった問題の一覧を返す。調べられないときはCheckErrorを出す。"""
    # 1. HTMLを読めるか確認する
    try:
        source = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CheckError("HTMLがUTF-8ではない") from None
    if not source.strip():
        raise CheckError("HTMLが空")

    # 2. gitleaksのバージョンを確認する
    check_gitleaks_version()

    # 3. gitleaksで見つけやすいように、HTMLを変換する
    #    decoded: 「&#64;」を「@」に戻すなど、書き方をそろえたHTML
    #    text: タグを除いた文字（タグで分かれたメールアドレスなどを見つけるため）
    parser = TextExtractor()
    parser.feed(source)
    parser.close()
    decoded = normalize(unescape(source))
    text = normalize("".join(parser.parts))

    # 4. 画像など、中の文字を調べられないものを探す
    problems = [f"中を調べられないタグ: <{tag}>" for tag in sorted(parser.embeds)]
    if DATA_URI.search(decoded):
        problems.append("中を調べられない埋め込みデータ: data:")

    # 5. 元のHTMLと変換した2種類を、gitleaksで調べる
    found = set()  # 見つかったルールID
    for label, view in (("元のHTML", source), ("変換したHTML", decoded), ("取り出した文字", text)):
        # 同じルールは、最初に見つかった変換結果だけを表示する
        findings = [f for f in scan(view) if f[0] not in found]
        found.update(rule for rule, _ in findings)
        problems += [f"{rule}: {label}の{line}行目" for rule, line in sorted(set(findings))]
    return problems


def check_or_exit(data):
    """問題があるとき、または調べられないときは、ここで処理を終える。"""
    try:
        problems = check(data)
    except CheckError as e:
        sys.exit(f"チェックできないため中止: {e}")
    if problems:
        sys.exit("機密情報の可能性があるため中止:\n" + "\n".join(f"- {p}" for p in problems))
    print("ルールのチェックOK")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("使い方: python3 check.py <HTMLファイル>")
    check_or_exit(Path(sys.argv[1]).read_bytes())
