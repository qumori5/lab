#!/usr/bin/env python3
"""a-Shell (iPhone) 用 Wikipedia リーダー。標準ライブラリのみ。
使い方:  python3 wiki.py [検索語]   / 言語変更: python3 wiki.py -l en Python
"""
import json, sys, textwrap, shutil, urllib.parse, urllib.request

LANG = "ja"
UA = "a-shell-wiki-reader/1.0"

def api(**p):
    p.update(format="json", formatversion="2")
    url = f"https://{LANG}.wikipedia.org/w/api.php?" + urllib.parse.urlencode(p)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)

def search(q):
    return [x["title"] for x in api(action="query", list="search", srsearch=q, srlimit=10)["query"]["search"]]

def article(title):
    pg = api(action="query", prop="extracts", explaintext=1, redirects=1, titles=title)["query"]["pages"][0]
    return pg.get("title", title), pg.get("extract") or "(本文なし)"

def width():
    return max(20, shutil.get_terminal_size((40, 20)).columns - 1)

def wrap(text):
    # 全角文字は幅2として折り返す
    w, out = width(), []
    for para in text.splitlines():
        line, n = "", 0
        for ch in para:
            cw = 2 if ord(ch) > 0x2E80 else 1
            if n + cw > w:
                out.append(line); line, n = "", 0
            line += ch; n += cw
        out.append(line)
    return out

def page(title, text):
    lines = wrap(text)
    h = max(5, shutil.get_terminal_size((40, 20)).lines - 3)
    i = 0
    while i < len(lines):
        print("\n".join(lines[i:i + h]))
        i += h
        if i >= len(lines): break
        c = input(f"-- {title} {i}/{len(lines)} [Enter:次 b:戻る q:終了] ").strip().lower()
        if c == "q": return
        if c == "b": i = max(0, i - 2 * h)

def main():
    global LANG
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "-l":
        LANG, args = args[1], args[2:]
    q = " ".join(args)
    while True:
        if not q:
            q = input(f"\n[{LANG}] 検索 (空でEnter=終了): ").strip()
            if not q: break
        try:
            res = search(q)
        except Exception as e:
            print("エラー:", e); q = ""; continue
        if not res:
            print("見つかりませんでした"); q = ""; continue
        for n, t in enumerate(res, 1):
            print(f"{n:2}. {t}")
        s = input("番号を選択 (Enter=再検索): ").strip()
        q = ""
        if s.isdigit() and 1 <= int(s) <= len(res):
            t, body = article(res[int(s) - 1])
            print(f"\n=== {t} ===\n")
            page(t, body)

if __name__ == "__main__":
    try: main()
    except (KeyboardInterrupt, EOFError): print()
