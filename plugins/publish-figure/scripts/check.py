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

GITLEAKS_VERSION = "8.30.1"
GITLEAKS_CONFIG = Path(__file__).resolve().with_name("gitleaks.toml")
LEAKS_FOUND = 10  # gitleaksのエラー（1）と区別する
NAMES_ENV = "PUBLISH_FIGURE_NAMES"
NAMES_FILE = Path.home() / ".config/publish-figure/names.txt"

# 途中にあっても、前後の文字をつなげるタグ
INLINE_TAGS = set("a b code em font i mark s small span strong sub sup tspan u wbr".split())
# 中の文字を調べられないタグ
EMBED_TAGS = set("audio embed feimage iframe image img object picture video".split())
DATA_URI = re.compile(r"data:\s*[a-z]+/", re.IGNORECASE)


class CheckError(Exception):
    """チェックできない。メッセージにHTMLの中身や氏名を入れないこと。"""


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.embeds = set()

    def handle_starttag(self, tag, attrs):
        if tag in EMBED_TAGS:
            self.embeds.add(tag)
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


def compact(text):
    """氏名を比べるため、空白と大文字・小文字の違いもなくす。"""
    return re.sub(r"\s+", "", normalize(text)).casefold()


def load_names():
    if NAMES_ENV in os.environ:
        text = os.environ[NAMES_ENV]
    else:
        try:
            text = NAMES_FILE.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            raise CheckError(f"氏名リストを読めない: {NAMES_FILE}") from None
    lines = (line.strip() for line in text.splitlines())
    names = {compact(line) for line in lines if line and not line.startswith("#")}
    if not names:
        raise CheckError("氏名リストが空")
    if any(len(name) < 2 for name in names):
        raise CheckError("氏名リストに1文字以下の名前がある。フルネームで登録する")
    return names


def run_gitleaks(args, text=""):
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
        raise CheckError(f"gitleaks {GITLEAKS_VERSION} がインストールされていない") from None
    except subprocess.TimeoutExpired:
        raise CheckError("gitleaksが時間内に終わらない") from None


def check_gitleaks_version():
    result = run_gitleaks(["version"])
    version = result.stdout.decode().strip().lstrip("v")
    if result.returncode != 0 or version != GITLEAKS_VERSION:
        raise CheckError(f"gitleaks {GITLEAKS_VERSION} が必要")


def scan(text):
    """gitleaksで見つけたルールIDと行番号を返す。"""
    result = run_gitleaks(
        [
            "stdin",
            "--config", str(GITLEAKS_CONFIG),
            "--exit-code", str(LEAKS_FOUND),
            "--ignore-gitleaks-allow",
            "--max-decode-depth", "3",
            "--redact=100",
            "--no-banner",
            "--log-level", "error",
            "--report-format", "json",
            "--report-path", "-",
        ],
        text,
    )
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
    try:
        source = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CheckError("HTMLがUTF-8ではない") from None
    if not source.strip():
        raise CheckError("HTMLが空")

    names = load_names()
    check_gitleaks_version()

    parser = TextExtractor()
    parser.feed(source)
    parser.close()
    decoded = normalize(unescape(source))
    text = normalize("".join(parser.parts))

    problems = [f"中を調べられないタグ: <{tag}>" for tag in sorted(parser.embeds)]
    if DATA_URI.search(decoded):
        problems.append("中を調べられない埋め込みデータ: data:")

    found = set()
    for label, view in (("元のHTML", source), ("変換したHTML", decoded), ("取り出した文字", text)):
        # 同じルールは、最初に見つかった変換結果だけを表示する
        findings = [f for f in scan(view) if f[0] not in found]
        found.update(rule for rule, _ in findings)
        problems += [f"{rule}: {label}の{line}行目" for rule, line in sorted(set(findings))]

    searchable = (compact(decoded), compact(text))
    if any(name in view for name in names for view in searchable):
        problems.append("登録した氏名")
    return problems


def check_or_exit(data):
    try:
        problems = check(data)
    except CheckError as e:
        sys.exit(f"チェックできないため中止: {e}")
    if problems:
        sys.exit("機密情報の可能性があるため中止:\n" + "\n".join(f"- {p}" for p in problems))
    print("チェックOK")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("使い方: python3 check.py <HTMLファイル>")
    check_or_exit(Path(sys.argv[1]).read_bytes())
