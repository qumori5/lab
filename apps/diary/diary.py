#!/usr/bin/env python3
"""diary.py - a-Shell(iPhone)向け 日記ツール。標準ライブラリのみ・1ファイル。

    python diary.py add 文章        今日の日記に「HH:MM 文章」を1行追記
                                    (文章が無ければ標準入力から。ショートカットからも使える)
    python diary.py list [件数]     日記の一覧(新しい順)
    python diary.py search 単語     全日記からキーワード検索
    python diary.py show [日付]     内容をシェルに表示(省略で今日)
    python diary.py path [日付]     ファイルのパスを表示

日付: 2026-12-01 / 12-01 / 12/1 / 20261201 / today(t) / yesterday(y) / -3(3日前)

保存先: ~/Dropbox/codes/diary/YYYY-MM-DD.md (UTF-8)。tt と同じ Dropbox の下。
  変更するには ~/.diaryrc (端末ごと) に  dir = ~/Dropbox/xxx/diary  と書く。
  環境変数 DIARY_DIR があればそちらが優先。親フォルダが無いときはエラーにする
  (Dropbox が未接続のまま、端末内に別の日記ができるのを防ぐため)。
長く書くときは、そのファイルを任意のテキストエディタで直接編集してよい。
"""
import os
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path



def read_rc():
    """~/.diaryrc の `dir = パス` を読む (DIARY_CONFIG で場所を変更可)。"""
    rc = Path(os.path.expanduser(os.environ.get("DIARY_CONFIG", "~/.diaryrc")))
    if not rc.exists():
        return None
    for n, line in enumerate(rc.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, sep, v = line.partition("=")
        if not sep or k.strip() != "dir" or not v.strip():
            raise SystemExit(f"err  bad config: {rc} line {n}")
        return v.strip()
    return None


def diary_dir():
    v = os.environ.get("DIARY_DIR") or read_rc() or "~/Dropbox/codes/diary"
    d = Path(os.path.expanduser(v))
    if not d.parent.is_dir():  # 同期フォルダが無い/未許可のとき、空の日記を見せない
        raise SystemExit(f"err  no such folder for diary: {d.parent}")
    return d


DIARY_DIR = diary_dir()
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WEEK = "月火水木金土日"


# ---------------------------------------------------------------- storage
def valid_date(s):
    if not DATE_RE.match(s or ""):
        return False
    try:
        datetime.strptime(s, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def path_for(d):
    return DIARY_DIR / (d + ".md")


def read_entry(d):
    try:
        return path_for(d).read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def write_entry(d, text):
    DIARY_DIR.mkdir(exist_ok=True)
    p = path_for(d)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    os.replace(tmp, p)  # 途中で止まっても壊れにくいよう、一時ファイル経由で置き換える


def list_dates():
    if not DIARY_DIR.is_dir():
        return []
    return sorted((p.stem for p in DIARY_DIR.glob("*.md") if valid_date(p.stem)), reverse=True)


def weekday(d):
    return WEEK[datetime.strptime(d, "%Y-%m-%d").weekday()]


def parse_date(spec):
    """'' / today / yesterday / y / -N / YYYY-MM-DD / MM-DD / M/D / YYYYMMDD -> 'YYYY-MM-DD'"""
    spec = (spec or "").strip().lower()
    today = date.today()
    if spec in ("", "today", "t"):
        return today.isoformat()
    if spec in ("yesterday", "y"):
        return (today - timedelta(days=1)).isoformat()
    if re.fullmatch(r"-\d+", spec):
        return (today - timedelta(days=int(spec[1:]))).isoformat()
    m = re.fullmatch(r"(?:(\d{4})[-/.]?)?(\d{1,2})[-/.](\d{1,2})", spec) or re.fullmatch(
        r"(\d{4})(\d{2})(\d{2})", spec
    )
    if m:
        y, mo, d = m.groups()
        try:
            return date(int(y or today.year), int(mo), int(d)).isoformat()
        except ValueError:
            pass
    raise SystemExit(f"日付を解釈できません: {spec!r}  (例: 2026-12-01, 12-01, yesterday, -3)")


# ---------------------------------------------------------------- commands
def first_line(text, n=50):
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:n]
    return ""


def cmd_add(text):
    text = text.strip("\n")
    if not text.strip():
        raise SystemExit("使い方: diary.py add 文章   (または echo 文章 | diary.py add)")
    d = date.today().isoformat()
    old = read_entry(d)
    if old and not old.endswith("\n"):
        old += "\n"
    write_entry(d, old + datetime.now().strftime("%H:%M ") + text + "\n")
    print(f"追記しました [{d}] {first_line(text, 40)}")


def cmd_list(limit):
    dates = list_dates()
    if not dates:
        print("まだ日記がありません")
    for d in dates[:limit]:
        text = read_entry(d)
        print(f"{d}（{weekday(d)}） {len(text):>5}字  {first_line(text)}")
    if len(dates) > limit:
        print(f"… 他 {len(dates) - limit} 件 (python diary.py list 100 で増やせます)")


def cmd_search(word):
    hits = 0
    for d in list_dates():
        for i, line in enumerate(read_entry(d).splitlines(), 1):
            if word.lower() in line.lower():
                print(f"{d}:{i}: {line.strip()[:80]}")
                hits += 1
    if not hits:
        print("見つかりません")


def cmd_show(d):
    text = read_entry(d)
    if not text:
        raise SystemExit(f"{d} の日記はありません")
    print(f"# {d}（{weekday(d)}）\n")
    print(text)


def main():
    cmd, rest = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if cmd == "add":
        text = " ".join(rest)
        if not text.strip() and not sys.stdin.isatty():
            text = sys.stdin.read()
        cmd_add(text)
    elif cmd in ("list", "ls"):
        cmd_list(int(rest[0]) if rest and rest[0].isdigit() else 30)
    elif cmd in ("search", "grep", "s"):
        if not rest:
            raise SystemExit("使い方: diary.py search 単語")
        cmd_search(" ".join(rest))
    elif cmd in ("show", "cat"):
        cmd_show(parse_date(rest[0] if rest else ""))
    elif cmd == "path":
        print(path_for(parse_date(rest[0] if rest else "")))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
