"""
intake.py — 큐레이터 링크 입력 화면

  python intake.py

브라우저에 릴스별 제품 목록(reels_found.json)이 열립니다.
제품마다 오늘의집 큐레이터 링크를 붙여넣고 "웹사이트 만들기"를 누르면
제품 정보 수집 → 커버 → index.html 생성까지 자동으로 진행됩니다.
링크를 비워둔 제품은 건너뜁니다. 입력한 링크는 intake_state.json 에 자동 저장됩니다.
"""

import json
import os
import subprocess
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image

ROOT = Path(__file__).parent
FOUND = ROOT / "reels_found.json"
STATE = ROOT / "intake_state.json"
CACHE = ROOT / "intake_cache"
PORT = 8765
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

lock = threading.Lock()
building = False


def load_rows() -> list:
    rows = json.loads(FOUND.read_text(encoding="utf-8"))
    for i, r in enumerate(rows):
        r["id"] = str(i)
    return rows


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict):
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def cache_cover(code: str):
    dest = CACHE / f"{code}.jpg"
    if dest.exists():
        return
    try:
        r = requests.get(f"https://www.instagram.com/p/{code}/media/?size=m",
                         headers={"User-Agent": UA}, timeout=25)
        if "image" in r.headers.get("content-type", ""):
            img = Image.open(BytesIO(r.content)).convert("RGB")
            img.thumbnail((270, 480))
            img.save(dest, "JPEG", quality=80)
    except Exception:
        pass


def snapshot() -> dict:
    """화면에 보여줄 현재 상태."""
    state = load_state()
    rows = []
    for r in load_rows():
        s = state.get(r["id"], {})
        done = bool(r.get("slug")) or s.get("status") == "done"
        rows.append({
            "id": r["id"],
            "code": r["code"],
            "kind": r.get("kind", "reel"),
            "brand": r.get("brand", ""),
            "product": r["product"],
            "date": r.get("date", ""),
            "link": s.get("link", ""),
            "status": "done" if done else s.get("status", ""),
            "message": s.get("message", ""),
            "search": "https://ohou.se/search/index?query="
                      + quote((r.get("brand", "") + " " + r["product"]).strip()),
        })
    rows.sort(key=lambda r: r["status"] == "done")   # 아직 링크가 없는 제품을 위로
    return {"rows": rows, "building": building}


def build_all():
    """링크가 입력된 제품을 차례로 파이프라인에 넣습니다."""
    global building
    rows = {r["id"]: r for r in load_rows()}
    with lock:
        state = load_state()
        todo = [i for i, s in state.items()
                if s.get("link") and s.get("status") != "done" and i in rows
                and not rows[i].get("slug")]
        for i in todo:
            state[i]["status"] = "queued"
            state[i]["message"] = ""
        save_state(state)

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    for i in todo:
        r = rows[i]
        with lock:
            state = load_state()
            state[i]["status"] = "running"
            save_state(state)
        cmd = [sys.executable, "pipeline.py", state[i]["link"],
               "--reel", f"https://www.instagram.com/{r.get('kind', 'reel')}/{r['code']}/",
               "--reel-date", r.get("date", ""),
               "--note", r.get("note", "")]
        p = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True)
        out = (p.stdout + p.stderr).decode("utf-8", errors="replace").strip().splitlines()
        with lock:
            state = load_state()
            if p.returncode == 0:
                state[i]["status"] = "done"
                state[i]["message"] = ""
            else:
                state[i]["status"] = "error"
                state[i]["message"] = out[-1][:200] if out else "알 수 없는 오류"
            save_state(state)
    building = False


PAGE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>큐레이터 링크 입력</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  :root { --text: #000; --text-2: #737373; --line: #DBDBDB; --brand: #B0703C; --brand-deep: #875A3A;
          --brand-tint: #F6EFE8; --ok: #2E7D4F; --bad: #C0392B; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial,
         'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif; font-size: 14px; line-height: 18px;
         color: var(--text); background: #fff; word-break: keep-all; padding-bottom: 96px; }
  header { background: var(--brand-tint); border-bottom: 1px solid var(--line); }
  .in { max-width: 760px; margin: 0 auto; padding: 0 20px; }
  header .in { padding-top: 24px; padding-bottom: 20px; }
  h1 { font-size: 22px; line-height: 28px; margin-bottom: 6px; }
  header p { color: var(--text-2); }
  .row { display: grid; grid-template-columns: 72px minmax(0, 1fr); gap: 14px; padding: 16px 0;
         border-bottom: 1px solid var(--line); }
  .row img { width: 72px; aspect-ratio: 9 / 16; object-fit: cover; border-radius: 8px;
             background: var(--brand-tint); display: block; }
  .brand { font-size: 12px; line-height: 16px; color: var(--text-2); }
  .name { font-weight: 600; }
  .links { display: flex; gap: 14px; margin: 6px 0 10px; }
  .links a { color: var(--brand-deep); font-weight: 600; text-decoration: none; }
  .links a:hover { text-decoration: underline; }
  input { width: 100%; font: inherit; padding: 10px 12px; border: 1px solid var(--line);
          border-radius: 8px; background: #FAFAFA; }
  input:focus { outline: 2px solid var(--brand); outline-offset: 0; background: #fff; }
  .status { margin-top: 6px; font-size: 12px; line-height: 16px; color: var(--text-2); min-height: 16px; }
  .status.done { color: var(--ok); font-weight: 600; }
  .status.error { color: var(--bad); }
  .status.running { color: var(--brand-deep); font-weight: 600; }
  .row.done input { display: none; }
  footer { position: fixed; left: 0; right: 0; bottom: 0; background: #fff; border-top: 1px solid var(--line); }
  footer .in { display: flex; align-items: center; gap: 14px; padding-top: 12px; padding-bottom: 12px; }
  #count { flex: 1; color: var(--text-2); }
  button { font: inherit; font-weight: 600; color: #fff; background: var(--brand); border: 0;
           border-radius: 8px; padding: 12px 20px; cursor: pointer; }
  button:disabled { opacity: .45; cursor: default; }
  #view { color: var(--brand-deep); font-weight: 600; text-decoration: none; }
</style>
</head>
<body>
<header><div class="in">
  <h1>큐레이터 링크 입력</h1>
  <p>릴스에 나온 제품마다 오늘의집 큐레이터 링크를 붙여넣으세요. 비워둔 제품은 건너뜁니다.</p>
</div></header>
<main class="in" id="list"></main>
<footer><div class="in">
  <span id="count"></span>
  <a id="view" href="/index.html" target="_blank">페이지 보기</a>
  <button id="build">웹사이트 만들기</button>
</div></footer>
<script>
const list = document.getElementById('list');
const label = {done: '페이지에 추가됨', queued: '대기 중', running: '만드는 중… (1~2분)', error: '실패: '};
let rows = [];

function esc(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; }

function render(data) {
  rows = data.rows;
  list.innerHTML = rows.map(r => `
    <div class="row ${r.status === 'done' ? 'done' : ''}" data-id="${r.id}">
      <img src="/intake_cache/${r.code}.jpg" alt="">
      <div>
        <p class="brand">${esc(r.brand)}</p>
        <p class="name">${esc(r.product)}</p>
        <div class="links">
          <a href="https://www.instagram.com/${r.kind}/${r.code}/" target="_blank" rel="noopener">${r.kind === 'p' ? '게시물 보기' : '릴스 보기'}</a>
          <a href="${r.search}" target="_blank" rel="noopener">오늘의집에서 찾기</a>
        </div>
        <input type="url" placeholder="큐레이터 링크 붙여넣기" value="${esc(r.link)}">
        <p class="status ${r.status}"></p>
      </div>
    </div>`).join('');
  list.querySelectorAll('input').forEach(inp => inp.addEventListener('input', onInput));
  update(data);
}

function update(data) {
  data.rows.forEach(r => {
    const el = list.querySelector(`.row[data-id="${r.id}"]`);
    if (!el) return;
    el.classList.toggle('done', r.status === 'done');
    const st = el.querySelector('.status');
    st.className = 'status ' + r.status;
    st.textContent = r.status ? label[r.status] + (r.status === 'error' ? r.message : '') : '';
  });
  rows = data.rows.map(r => ({...r, link: currentLink(r.id, r.link)}));
  const ready = rows.filter(r => r.link && r.status !== 'done').length;
  const done = rows.filter(r => r.status === 'done').length;
  document.getElementById('count').textContent = `추가됨 ${done}개 · 새로 입력 ${ready}개`;
  document.getElementById('build').disabled = data.building || ready === 0;
  document.getElementById('build').textContent = data.building ? '만드는 중…' : '웹사이트 만들기';
}

function currentLink(id, fallback) {
  const inp = list.querySelector(`.row[data-id="${id}"] input`);
  return inp ? inp.value.trim() : fallback;
}

let timer;
function onInput(e) {
  const id = e.target.closest('.row').dataset.id;
  clearTimeout(timer);
  timer = setTimeout(() => {
    fetch('/save', {method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({id, link: e.target.value.trim()})})
      .then(r => r.json()).then(update);
  }, 300);
}

document.getElementById('build').addEventListener('click', () => {
  fetch('/build', {method: 'POST'}).then(r => r.json()).then(update);
});

fetch('/state').then(r => r.json()).then(render);
setInterval(() => fetch('/state').then(r => r.json()).then(update), 2500);
</script>
</body>
</html>
"""


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, *a):
        pass

    def _json(self, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/intake"):
            body = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/state":
            self._json(snapshot())
        else:
            super().do_GET()

    def do_POST(self):
        global building
        length = int(self.headers.get("Content-Length") or 0)
        data = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/save":
            with lock:
                state = load_state()
                entry = state.setdefault(str(data["id"]), {})
                if entry.get("link") != data["link"]:
                    entry["link"] = data["link"]
                    if entry.get("status") != "running":
                        entry["status"] = ""
                        entry["message"] = ""
                save_state(state)
        elif self.path == "/build":
            if not building:
                building = True
                threading.Thread(target=build_all, daemon=True).start()
        self._json(snapshot())


def main():
    CACHE.mkdir(exist_ok=True)
    codes = sorted({r["code"] for r in load_rows()})
    print(f"[intake] 릴스 커버 {len(codes)}개 준비 중...")
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(cache_cover, codes))
    url = f"http://localhost:{PORT}/"
    print(f"[intake] {url} 에서 열립니다. 끝내려면 Ctrl+C")
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
