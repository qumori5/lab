#!/usr/bin/env python3
"""diary.py - a-Shell(iPhone)向け 日記アプリ。標準ライブラリのみ・1ファイル。

使い方:
    python diary.py            # サーバー起動 + 内蔵ブラウザ(またはPCのブラウザ)で開く
    python diary.py --port 8765
    python diary.py --no-open  # ブラウザを開かない

保存先: ~/Documents/diary/YYYY-MM-DD.md (UTF-8)
        環境変数 DIARY_DIR で変更可能。

終了: 画面右上の「終了」ボタン、またはターミナルで Ctrl+C。
"""
import argparse
import html
import json
import os
import re
import sys
import threading
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlparse

DIARY_DIR = Path(os.environ.get("DIARY_DIR") or (Path.home() / "Documents" / "diary"))
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_BODY = 5 * 1024 * 1024
WEEK = "月火水木金土日"

stop_event = threading.Event()
write_lock = threading.Lock()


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
            # 空になったら(既存ファイルがあれば)削除、なければ何も作らない
            if p.exists():
                p.unlink()
            return
        DIARY_DIR.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8", newline="")
        os.replace(tmp, p)


def list_dates():
    if not DIARY_DIR.is_dir():
        return []
    return sorted(
        (p.stem for p in DIARY_DIR.glob("*.md") if valid_date(p.stem)), reverse=True
    )


def weekday(d):
    return WEEK[datetime.strptime(d, "%Y-%m-%d").weekday()]


def snippet(text, q=None, n=60):
    flat = " ".join(text.split())
    if q:
        i = flat.lower().find(q.lower())
        if i >= 0:
            a = max(0, i - n // 3)
            return ("…" if a else "") + flat[a : a + n]
    return flat[:n]


# ---------------------------------------------------------------- pages
CSS = """
*{box-sizing:border-box}
html,body{margin:0;padding:0}
body{font-family:-apple-system,"Hiragino Sans",sans-serif;font-size:18px;
 line-height:1.6;color:#111;background:#fff;-webkit-text-size-adjust:100%}
header{display:flex;align-items:center;gap:8px;padding:8px 12px;
 border-bottom:1px solid #ddd;position:sticky;top:0;background:#fff;z-index:1}
header h1{font-size:18px;margin:0;flex:1;font-weight:600}
a.btn,button{font:inherit;font-size:17px;min-height:48px;min-width:48px;padding:0 16px;
 border:1px solid #888;border-radius:10px;background:#f3f3f3;color:#111;
 text-decoration:none;display:inline-flex;align-items:center;justify-content:center}
button.primary{background:#111;color:#fff;border-color:#111}
button.danger{color:#b00020;border-color:#b00020}
main{padding:12px}
textarea{width:100%;height:calc(100vh - 150px);height:calc(100dvh - 150px);
 font:inherit;font-size:18px;line-height:1.7;padding:12px;border:1px solid #ccc;
 border-radius:10px;resize:none}
.bar{display:flex;gap:8px;align-items:center;padding:8px 12px;border-top:1px solid #ddd}
.bar #st{flex:1;color:#666;font-size:15px}
form.search{display:flex;gap:8px;margin-bottom:12px}
form.search input{flex:1;min-width:0;font:inherit;font-size:18px;padding:0 12px;
 min-height:48px;border:1px solid #888;border-radius:10px}
ul{list-style:none;margin:0;padding:0}
li a{display:block;padding:12px 4px;border-bottom:1px solid #eee;color:inherit;text-decoration:none}
li .d{font-weight:600}
li .s{color:#666;font-size:15px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.empty{color:#666;padding:16px 4px}
"""


def page(title, body, script=""):
    return (
        "<!doctype html><html lang=ja><head><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1,viewport-fit=cover'>"
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>"
        f"{body}<script>{script}</script></body></html>"
    )


QUIT_JS = """
let qTimer=null;
async function quitApp(b){
 if(!b.dataset.armed){
  b.dataset.armed='1';b.dataset.label=b.textContent;b.textContent='もう一度押す';
  b.style.background='#b00020';b.style.color='#fff';
  qTimer=setTimeout(()=>{delete b.dataset.armed;b.textContent=b.dataset.label;b.style.background='';b.style.color=''},3000);
  return;
 }
 clearTimeout(qTimer);
 if(window.__flush) await window.__flush();
 try{await fetch('/api/quit',{method:'POST',headers:{'X-Diary':'1'}});}catch(e){}
 document.body.innerHTML='<main><p>終了しました。このページは閉じてかまいません。</p></main>';
}
"""


def editor_page(d):
    text = read_entry(d)
    today = date.today().isoformat()
    label = f"{d}（{weekday(d)}）" + ("　今日" if d == today else "")
    body = f"""
<header><h1>{html.escape(label)}</h1>
<a class=btn href="/list">一覧</a><button class=danger onclick="quitApp(this)">終了</button></header>
<main><textarea id=t autocapitalize=off autocomplete=off spellcheck=false
 placeholder="今日のできごとを書く…">{html.escape(text)}</textarea></main>
<div class=bar><span id=st>読み込み済み</span>
<button class=primary id=save>保存</button></div>"""
    js = (
        QUIT_JS
        + """
const DATE=%s,t=document.getElementById('t'),st=document.getElementById('st');
let last=t.value,timer=null,inflight=Promise.resolve();
function setSt(s){st.textContent=s}
function save(ka){
 const v=t.value; if(v===last) {setSt('保存済み');return inflight}
 setSt('保存中…');
 inflight=inflight.then(()=>fetch('/api/save',{method:'POST',keepalive:ka===true,
  headers:{'Content-Type':'application/json','X-Diary':'1'},
  body:JSON.stringify({date:DATE,text:v})}))
 .then(r=>{if(!r.ok)return r.text().then(m=>{throw new Error(r.status+' '+m)});last=v;setSt(t.value===v?'保存済み '+new Date().toLocaleTimeString():'未保存…')})
 .catch(e=>setSt('⚠ 保存失敗: '+(e&&e.message||e)));
 return inflight;
}
window.__flush=()=>{clearTimeout(timer);return save()};
t.addEventListener('input',()=>{setSt('未保存…');clearTimeout(timer);timer=setTimeout(save,1500)});
document.getElementById('save').onclick=()=>{clearTimeout(timer);save()};
document.addEventListener('visibilitychange',()=>{if(document.hidden)window.__flush()});
window.addEventListener('pagehide',()=>{clearTimeout(timer);save(true)});
document.querySelector('a.btn').addEventListener('click',e=>{
 e.preventDefault();const h=e.currentTarget.href;window.__flush().then(()=>location.href=h)});
"""
        % json.dumps(d)
    )
    return page(d, body, js)


def list_page(q):
    q = (q or "").strip()
    rows = []
    for d in list_dates():
        text = read_entry(d)
        if q and q.lower() not in text.lower():
            continue
        rows.append(
            f'<li><a href="/d/{d}"><div class=d>{d}（{weekday(d)}）</div>'
            f'<div class=s>{html.escape(snippet(text, q))}</div></a></li>'
        )
    today = date.today().isoformat()
    body = f"""
<header><h1>日記一覧</h1><a class=btn href="/d/{today}">今日</a>
<button class=danger onclick="quitApp(this)">終了</button></header>
<main><form class=search action=/list method=get>
<input type=search name=q value="{html.escape(q, quote=True)}" placeholder="キーワード検索">
<button class=primary type=submit>検索</button></form>
{'<ul>' + ''.join(rows) + '</ul>' if rows else '<div class=empty>' + ('見つかりません' if q else 'まだ日記がありません') + '</div>'}
</main>"""
    return page("日記一覧", body, QUIT_JS)


# ---------------------------------------------------------------- server
class Handler(BaseHTTPRequestHandler):
    server_version = "Diary/1.0"

    def log_message(self, fmt, *args):  # 静かに
        pass

    def _host_ok(self):
        # DNS rebinding対策: localhost系のHostのみ許可
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in ("localhost", "127.0.0.1", "::1")

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json")

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "forbidden", "text/plain")
        u = urlparse(self.path)
        if u.path == "/":
            self.send_response(302)
            self.send_header("Location", "/d/" + date.today().isoformat())
            self.end_headers()
        elif u.path.startswith("/d/") and valid_date(u.path[3:]):
            self._send(200, editor_page(u.path[3:]))
        elif u.path == "/list":
            q = parse_qs(u.query).get("q", [""])[0]
            self._send(200, list_page(q))
        else:
            self._send(404, "not found", "text/plain")

    def do_POST(self):
        # X-Diaryヘッダ必須(他サイトからの単純なPOSTを拒否)
        if not self._host_ok() or self.headers.get("X-Diary") != "1":
            return self._json(403, {"ok": False})
        u = urlparse(self.path)
        if u.path == "/api/quit":
            self._json(200, {"ok": True})
            stop_event.set()
            return
        if u.path == "/api/save":
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY:
                    return self._json(413, {"ok": False})
                obj = json.loads(self.rfile.read(n).decode("utf-8"))
                d, text = obj["date"], obj["text"]
                if not valid_date(d) or not isinstance(text, str):
                    raise ValueError
                write_entry(d, text)
            except (ValueError, KeyError, TypeError) as e:
                return self._json(400, {"ok": False, "error": "bad request: %r" % e})
            except Exception as e:  # OSErrorなど: ターミナルにも出す
                import traceback
                traceback.print_exc()
                return self._json(500, {"ok": False, "error": "%s: %s" % (type(e).__name__, e)})
            return self._json(200, {"ok": True})
        self._json(404, {"ok": False})


def make_server(port):
    # 指定ポートが埋まっていたら次の数ポートを試し、最後は空きポートを自動割当
    for p in [port + i for i in range(10)] + [0]:
        try:
            return ThreadingHTTPServer(("127.0.0.1", p), Handler)
        except OSError:
            continue
    raise SystemExit("サーバーを起動できませんでした")


def open_browser(url):
    """a-Shellなら内蔵ブラウザ、それ以外は通常のブラウザで開く。"""
    if sys.platform == "ios" or os.path.exists("/private/var/mobile"):
        # サーバーは別スレッドで動いているので、ここでos.systemを呼んでもブロックされない
        if os.system(f"internalbrowser {url}") == 0:
            return "internalbrowser"
    if webbrowser.open(url):
        return "webbrowser"
    return None


def main():
    ap = argparse.ArgumentParser(description="a-Shell向け日記アプリ")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true", help="ブラウザを開かない")
    args = ap.parse_args()

    srv = make_server(args.port)
    url = f"http://localhost:{srv.server_address[1]}/"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"日記フォルダ: {DIARY_DIR}")
    print(f"起動しました: {url}")
    print("終了: 画面の「終了」ボタン または Ctrl+C")

    if not args.no_open:
        how = open_browser(url)
        if how is None:
            print("ブラウザを自動で開けませんでした。上のURLを開いてください。")

    try:
        while not stop_event.wait(0.5):
            pass
    except KeyboardInterrupt:
        print("\nCtrl+C で終了します")
    srv.shutdown()
    srv.server_close()
    print("終了しました")


if __name__ == "__main__":
    main()
