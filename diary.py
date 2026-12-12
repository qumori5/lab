#!/usr/bin/env python3
"""diary.py - a-Shell(iPhone)向け 日記アプリ。標準ライブラリのみ・1ファイル。

ブラウザには「入力欄だけ」を出し、それ以外はシェルで操作します。

    python diary.py                 今日の日記を書く(内蔵ブラウザが開く)
    python diary.py yesterday       昨日を書く   (y でも可)
    python diary.py -3              3日前を書く
    python diary.py 2026-12-01      日付を指定して書く (12-01 / 12/1 / 20261201 も可)
    python diary.py list [件数]     日記の一覧(新しい順)
    python diary.py search 単語     全日記からキーワード検索
    python diary.py show 日付       内容をシェルに表示
    python diary.py add 文章        今日の日記に「HH:MM 文章」を1行追記(文章が無ければ標準入力)
    python diary.py path [日付]     ファイルのパスを表示

書く画面の終了: シェルに戻って Enter (または Ctrl+C)。
保存は自動(入力が止まると保存、画面を離れるときも保存)。
保存先: ~/Documents/diary/YYYY-MM-DD.md (UTF-8)。環境変数 DIARY_DIR で変更可。
"""
import argparse
import html
import json
import os
import re
import sys
import threading
import webbrowser
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIARY_DIR = Path(os.environ.get("DIARY_DIR") or (Path.home() / "Documents" / "diary"))
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_BODY = 5 * 1024 * 1024
WEEK = "月火水木金土日"

write_lock = threading.Lock()
TARGET_DATE = ""  # エディタで開いている日付(サーバー起動時に決まる)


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
    p = path_for(d)
    with write_lock:
        if not text.strip():
            if p.exists():  # 空にしたらファイルも消す(空ファイルは作らない)
                p.unlink()
            return
        DIARY_DIR.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8", newline="")
        os.replace(tmp, p)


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


# ---------------------------------------------------------------- editor page
PAGE = """<!doctype html><html lang=ja><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name=color-scheme content="light dark"><title>__TITLE__</title><style>
:root{--bg:#fff;--fg:#111;--mute:#888}
@media(prefers-color-scheme:dark){:root{--bg:#121212;--fg:#e8e8e8;--mute:#777}}
*{box-sizing:border-box}
html,body{margin:0;height:100%;background:var(--bg)}
body{height:100vh;height:100dvh;overflow:hidden;display:flex;position:relative}
#t{flex:1;width:100%;border:0;outline:0;resize:none;border-radius:0;-webkit-appearance:none;
 background:var(--bg);color:var(--fg);font:18px/1.8 -apple-system,"Hiragino Sans",sans-serif;
 padding:16px 18px 34px;-webkit-text-size-adjust:100%}
#st{position:absolute;right:10px;bottom:6px;font:12px/1 sans-serif;color:var(--mute);pointer-events:none}
#t::placeholder{color:var(--mute)}
#err{display:none;position:fixed;top:0;left:0;right:0;padding:8px 12px;background:#b00020;
 color:#fff;font:14px/1.4 sans-serif;z-index:9}
</style></head><body>
<div id=err></div><div id=st></div>
<textarea id=t autocapitalize=off autocomplete=off autocorrect=off spellcheck=false
 placeholder="…">__TEXT__</textarea>
<script>
const DATE=__DATE__,t=document.getElementById('t'),err=document.getElementById('err'),st=document.getElementById('st');
let last=t.value,timer=null,inflight=Promise.resolve();
function setSt(s){st.textContent=s}
function save(ka){
 const v=t.value;if(v===last){setSt(last||t.value?'保存済み':'');return inflight}
 setSt('保存中…');
 inflight=inflight.then(()=>fetch('/api/save',{method:'POST',keepalive:ka===true,
  headers:{'Content-Type':'application/json','X-Diary':'1'},
  body:JSON.stringify({date:DATE,text:v})}))
 .then(r=>{if(!r.ok)return r.text().then(m=>{throw new Error(r.status+' '+m)});last=v;err.style.display='none';setSt(t.value===v?'保存済み':'未保存')})
 .catch(e=>{err.textContent='⚠ 保存できていません: '+(e&&e.message||e)+'（アプリは終了していませんか？）';err.style.display='block';setSt('未保存')});
 return inflight;
}
const flush=()=>{clearTimeout(timer);return save()};
t.addEventListener('input',()=>{setSt('未保存');clearTimeout(timer);timer=setTimeout(save,800)});
document.addEventListener('visibilitychange',()=>{if(document.hidden)flush()});
window.addEventListener('pagehide',()=>{clearTimeout(timer);save(true)});
/* キーボード表示中も入力欄が画面内に収まるようにする */
function fit(){const v=window.visualViewport;if(v){document.body.style.height=v.height+'px';window.scrollTo(0,0)}}
if(window.visualViewport){visualViewport.addEventListener('resize',fit);visualViewport.addEventListener('scroll',fit);fit()}
setSt(t.value?'保存済み':'');
t.focus({preventScroll:true});t.setSelectionRange(t.value.length,t.value.length);t.scrollTop=t.scrollHeight;
</script></body></html>"""


def editor_page(d):
    return (
        PAGE.replace("__TITLE__", html.escape(d))
        .replace("__DATE__", json.dumps(d))
        .replace("__TEXT__", html.escape(read_entry(d)))
    )


# ---------------------------------------------------------------- server
class Handler(BaseHTTPRequestHandler):
    server_version = "Diary/2.0"

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self):  # DNS rebinding対策
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in ("localhost", "127.0.0.1", "::1")

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "forbidden", "text/plain")
        if self.path.split("?")[0] == "/":
            self._send(200, editor_page(TARGET_DATE))
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        # 他サイトからの書き込みを防ぐ(Host確認 + 独自ヘッダ必須)
        if not self._host_ok() or self.headers.get("X-Diary") != "1":
            return self._json(403, {"ok": False})
        if self.path != "/api/save":
            return self._json(404, {"ok": False})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._json(413, {"ok": False})
            obj = json.loads(self.rfile.read(n).decode("utf-8"))
            d, text = obj["date"], obj["text"]
            if d != TARGET_DATE or not isinstance(text, str):
                raise ValueError("date mismatch")
            write_entry(d, text)
        except (ValueError, KeyError, TypeError) as e:
            return self._json(400, {"ok": False, "error": "bad request: %r" % e})
        except Exception as e:
            import traceback

            traceback.print_exc()
            return self._json(500, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})
        self._json(200, {"ok": True})


def make_server(port):
    for p in [port + i for i in range(10)] + [0]:
        try:
            return ThreadingHTTPServer(("127.0.0.1", p), Handler)
        except OSError:
            continue
    raise SystemExit("サーバーを起動できませんでした")


def open_browser(url):
    """a-Shellなら内蔵ブラウザ(サーバーは別スレッドなのでos.systemで呼んでもブロックされない)。
    それ以外の環境では通常のブラウザ。"""
    if sys.platform == "ios" or os.path.exists("/private/var/mobile"):
        if os.system(f'internalbrowser "{url}"') == 0:
            return True
    return bool(webbrowser.open(url))


def cmd_edit(d, port, no_open):
    global TARGET_DATE
    TARGET_DATE = d
    srv = make_server(port)
    url = f"http://localhost:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"{d}（{weekday(d)}）を開きます  {path_for(d)}")
    print(f"  {url}")
    if not no_open and not open_browser(url):
        print("ブラウザを自動で開けませんでした。上のURLを開いてください。")
    print("終わったらここに戻って Enter（または Ctrl+C）で終了")
    try:
        if sys.stdin.isatty():
            input()
        else:
            threading.Event().wait()
    except (KeyboardInterrupt, EOFError):
        pass
    srv.shutdown()
    srv.server_close()
    print("終了しました")


# ---------------------------------------------------------------- shell commands
def first_line(text, n=50):
    for line in text.splitlines():
        if line.strip():
            return line.strip()[:n]
    return ""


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


def cmd_show(d):
    text = read_entry(d)
    if not text:
        raise SystemExit(f"{d} の日記はありません")
    print(f"# {d}（{weekday(d)}）\n")
    print(text)


def main():
    # add は文章が「-」で始まっても受け取れるよう、argparseを通さず先に処理する
    if len(sys.argv) > 1 and sys.argv[1] == "add":
        text = " ".join(sys.argv[2:])
        return cmd_add(text if text.strip() else (sys.stdin.read() if not sys.stdin.isatty() else ""))
    ap = argparse.ArgumentParser(
        description="a-Shell向け日記アプリ。例: diary.py / diary.py y / diary.py list / diary.py search 旅行",
    )
    ap.add_argument("args", nargs="*", help="日付 | list [N] | search 単語 | show 日付 | path [日付]")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true", help="ブラウザを開かない")
    a = ap.parse_args()
    cmd, rest = (a.args[0], a.args[1:]) if a.args else ("", [])

    if cmd in ("list", "ls"):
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
        if cmd == "edit":
            cmd, rest = (rest[0] if rest else ""), rest[1:]
        cmd_edit(parse_date(cmd), a.port, a.no_open)


if __name__ == "__main__":
    main()
