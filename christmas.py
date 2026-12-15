"""christmas.py — 크리스마스 탭 (크리스마스 집들이 준비물)

  python christmas.py          링크 입력 페이지를 브라우저로 엽니다.
                               '완성하기'를 누르면 제품 사진 수집 → index.html 생성 → GitHub 배포까지 한 번에 합니다.
  python christmas.py build    christmas.json 으로 index.html 만 다시 만듭니다 (배포 안 함).
  python christmas.py apply F  '크리스마스 링크 넣기' 페이지(claude.ai 아티팩트)에서 제출한 JSON 을 반영하고 배포합니다.
                               릴스 URL 을 넣으면 릴스 탭 맨 앞에 그 릴스가 생기고, 누르면 제품 전체 목록이 함께 열립니다.

데이터: christmas.json  (items: no, store, name, option, price, regular, point, emoji, link, image)
사진:   images/christmas/NN.jpg  (링크의 og:image 를 og_image.js 로 가져옵니다)
page.py 가 index.html 을 만들 때 inject() 로 '크리스마스' 탭을 끼워 넣습니다.
"""
import json
import re
import subprocess
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "christmas.json"
IMG_DIR = ROOT / "images" / "christmas"
PORT = 8766

STORES = {
    "ohouse": {"label": "오늘의집", "glyph": "오", "color": "#469DF5", "hosts": ("ozip.me", "ohou.se")},
    "ikea": {"label": "이케아", "glyph": "I", "color": "#0058A3", "hosts": ("ikea.com",)},
    "modernhouse": {"label": "모던하우스", "glyph": "M", "color": "#2B2B2B", "hosts": ("elandmall.co.kr", "mhmall.co.kr")},
    "traders": {"label": "트레이더스", "glyph": "T", "color": "#C8102E", "hosts": ("emart.com", "ssg.com", "traders.co.kr")},
}
NO_LINK = {"traders": "매장 구매", "ikea": "매장·온라인", "modernhouse": "매장 구매"}


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def save(data):
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _reel_code(url):
    m = re.search(r"instagram\.com/(?:[^/]+/)?(reels?|p|tv)/([A-Za-z0-9_-]+)", url or "")
    return (("p" if m.group(1) == "p" else "reel"), m.group(2)) if m else (None, None)


# ----------------------------------------------------------------- page

CSS = """
/* 릴스 하나에 제품 전부: 릴스 칸의 제품 묶음 + 모달 속 목록 */
.xm-bundle { grid-template-columns: minmax(0, 1fr); }
.xm-thumbs { display: flex; align-items: center; }
.xm-thumbs i { width: 34px; height: 34px; border-radius: 50%; border: 2px solid #fff; background: #FBEDEA center / cover; margin-right: -8px; display: flex; align-items: center; justify-content: center; font-style: normal; font-size: 16px; box-shadow: 0 4px 10px -6px rgba(15, 23, 42, .4); }
.xm-thumbs b { margin-left: 14px; font-size: 12px; color: var(--text-2); font-weight: 600; }
.xm-open { display: flex; align-items: center; justify-content: center; gap: 6px; font: inherit; font-weight: 700; font-size: 13px; color: #fff; background: linear-gradient(180deg, #C9372C, #9E1F17); border: 0; border-radius: 12px; padding: 9px 10px; cursor: pointer; }
.xm-list { display: none; }
.modal.xm .player { max-height: 56vh; }
.modal.xm .buy { display: block; max-height: 38vh; overflow-y: auto; padding: 10px; }
.modal.xm .xm-list { display: flex; flex-direction: column; gap: 6px; }
.xm-list h3 { font-size: 14px; line-height: 18px; padding: 2px 4px 4px; }
.xm-list h3 em { font-style: normal; color: #B3261E; }
.xm-row { display: grid; grid-template-columns: 22px 44px minmax(0, 1fr) auto; gap: 8px; align-items: center; padding: 6px; border-radius: 12px; background: rgba(255, 255, 255, .8); color: var(--text); text-decoration: none; }
a.xm-row:hover { box-shadow: inset 0 0 0 1px var(--s); }
.xm-row > span:first-child { font-size: 12px; font-weight: 800; color: #B3261E; text-align: center; }
.xm-row .t { width: 44px; height: 44px; border-radius: 8px; background: #FBEDEA center / cover; display: flex; align-items: center; justify-content: center; font-size: 22px; }
.xm-row .n { font-size: 13px; line-height: 17px; font-weight: 600; }
.xm-row .n small { display: block; font-size: 11px; font-weight: 400; color: var(--text-2); }
.xm-row .p { display: flex; align-items: center; gap: 5px; font-size: 13px; font-weight: 700; white-space: nowrap; }
a.xm-row .p::after { content: '\\203A'; font-size: 16px; color: var(--s); }
.tab[data-filter="크리스마스"]:not(.active) { color: #B3261E; }
@media (max-width: 640px) {
  .xm-thumbs i { width: 22px; height: 22px; font-size: 11px; margin-right: -6px; }
  .xm-thumbs b { margin-left: 10px; font-size: 10px; }
  .xm-open { font-size: 11px; padding: 6px; border-radius: 8px; }
  .modal.xm .player { max-height: 50vh; }
  .modal.xm .buy { max-height: 42vh; }
}
"""

JS = """
(() => {
  const modal = document.getElementById('modal'), list = document.getElementById('xm-list');
  if (!list) return;
  const open = (kind, code) => {
    document.getElementById('player').src = 'https://www.instagram.com/' + kind + '/' + code + '/embed/';
    const c = list.cloneNode(true); c.removeAttribute('id');
    document.getElementById('m-buy').replaceChildren(c);
    modal.classList.add('open', 'xm');
  };
  document.querySelectorAll('[data-xm-reel]').forEach(b => b.addEventListener('click', e => {
    e.stopPropagation();
    open(b.dataset.kind, b.dataset.code);
  }));
  new MutationObserver(() => { if (!modal.classList.contains('open')) modal.classList.remove('xm'); })
    .observe(modal, {attributes: true, attributeFilter: ['class']});
  if (location.hash === '#christmas') {        // 댓글로 보내는 링크: 릴스 탭의 크리스마스 칩을 바로 엽니다
    const tile = document.querySelector('.pick[data-category="크리스마스"]');
    if (tile) { view.type = tile.dataset.type; view.store = 'all'; view.cat = '크리스마스'; applyView(); }
  }
})();
"""


def _thumb(it, cls):
    if it.get("image"):
        return '<i class="%s" style="background-image:url(%s)"></i>' % (cls, escape(it["image"], quote=True))
    return '<i class="%s">%s</i>' % (cls, escape(it.get("emoji") or "🎄"))


def _list(items, title):
    """릴스 모달 아래에 뜨는 제품 전체 목록 (숨겨 두었다가 복사해 씁니다)."""
    e = lambda v: escape(str(v or ""), quote=True)
    rows = []
    for it in items:
        st = STORES.get(it["store"], STORES["ohouse"])
        link = (it.get("link") or "").strip()
        price = e(it.get("price")) or (st["label"] if link else NO_LINK.get(it["store"], "준비 중"))
        inner = ('<span>%d</span>%s<span class="n">%s<small>%s%s</small></span><span class="p">%s</span>') % (
            it["no"], _thumb(it, "t").replace("<i ", "<span ").replace("</i>", "</span>"), e(it["name"]),
            st["label"], " · " + e(it["option"]) if it.get("option") else "", price)
        if link:
            rows.append('<a class="xm-row" style="--s:%s" href="%s" target="_blank" rel="noopener sponsored">%s</a>' % (
                st["color"], e(link), inner))
        else:
            rows.append('<div class="xm-row">%s</div>' % inner)
    return '  <div class="xm-list" id="xm-list"><h3><em>%s</em> %d종</h3>%s</div>' % (e(title), len(items), "".join(rows))


def _reel_cover(code, items):
    """릴스 커버를 covers/xmas-CODE.jpg 로. 못 가져오면 첫 제품 사진."""
    dest = ROOT / "covers" / ("xmas-%s.jpg" % code)
    if not dest.exists():
        try:
            import template
            src = template.cover(code)
            if src:
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(Path(src).read_bytes())
        except Exception:
            pass
    if dest.exists():
        return dest.relative_to(ROOT).as_posix()
    return next((it["image"] for it in items if it.get("image")), "")


def _reel_tile(kind, code, items, title, attrs):
    e = lambda v: escape(str(v or ""), quote=True)
    cover = _reel_cover(code, items)
    img = '<img src="%s" alt="" loading="lazy">' % e(cover) if cover else ""
    thumbs = "".join(_thumb(it, "") for it in items[:5])
    more = '<b>+%d</b>' % (len(items) - 5) if len(items) > 5 else ""
    return ('    <article class="pick" data-type="%s" data-category="크리스마스" data-stores="ohouse">\n'
            '      <button class="reel"%s aria-label="%s">%s<span class="play"></span></button>\n'
            '      <div class="buy glass xm-bundle"><p class="buy-name">%s %d종</p><div class="xm-thumbs">%s%s</div>'
            '<button class="xm-open"%s>제품 %d개 한 번에 보기</button></div>\n    </article>') % (
        kind, attrs, e(title), img, e(title), len(items), thumbs, more, attrs, len(items))


def inject(html, data=None):
    """page.py 가 만든 index.html 에 크리스마스 릴스를 끼워 넣습니다.

    릴스 탭 맨 앞에 릴스 하나(제품 전부 묶음)를 넣고, 카테고리 칩에 '크리스마스'를 '모든 종류' 바로 뒤에 둡니다.
    릴스 URL 이 아직 없으면 아무것도 넣지 않습니다.
    """
    data = data or (load() if DATA.exists() else None)
    if not data or not data.get("items"):
        return html
    kind, code = _reel_code(data.get("reel_url"))
    if not code:
        return html
    items = sorted(data["items"], key=lambda x: x["no"])
    title = data.get("title") or "크리스마스"
    attrs = ' data-xm-reel data-kind="%s" data-code="%s"' % (kind, escape(code, quote=True))

    html = html.replace('\n  <div class="feed">', '\n' + _list(items, title) + '\n  <div class="feed">', 1)
    html = html.replace('<div class="feed">\n', '<div class="feed">\n' + _reel_tile(kind, code, items, title, attrs) + '\n', 1)
    # 게시물/릴스 버튼의 개수 +1
    html = re.sub(r'(data-type="%s" aria-label="[^"]*?)(\d+)(개">.*?<i>)(\d+)(</i>)' % kind,
                  lambda m: "%s%d%s%d%s" % (m[1], int(m[2]) + 1, m[3], int(m[4]) + 1, m[5]), html, count=1)
    # 카테고리 칩: '모든 종류'(또는 '전체') 바로 뒤에 크리스마스
    chip = '<button class="tab glass" data-key="cat" data-filter="크리스마스">크리스마스 <span>1</span></button>'
    html, n = re.subn(r'(<button class="tab glass[^"]*" data-key="cat" data-filter="all">.*?</button>)',
                      lambda m: m[1] + chip, html, count=1)
    if not n:
        print("[christmas] 카테고리 칩 자리를 찾지 못했어요 (칩 없이 릴스만 넣음)")
    html = html.replace("</style>", CSS + "</style>", 1)
    html = html.replace("</script>\n</body>", JS + "</script>\n</body>", 1)
    return html



def fetch_image(it):
    """링크 페이지의 대표 사진을 images/christmas/NN.jpg 로 저장합니다. 성공하면 경로, 아니면 ''."""
    import requests
    from PIL import Image
    link = (it.get("link") or "").strip()
    if not link:
        return ""
    try:
        r = subprocess.run(["node", "og_image.js", link], capture_output=True, cwd=ROOT, timeout=90)
        info = json.loads(r.stdout.decode("utf-8", "replace") or "{}")
        url = info.get("image") or ""
        if not url:
            return ""
        if url.startswith("//"):
            url = "https:" + url
        res = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        res.raise_for_status()
        im = Image.open(BytesIO(res.content)).convert("RGB")
        side = min(im.size)                  # 가운데를 정사각형으로
        left, top = (im.width - side) // 2, (im.height - side) // 2
        im = im.crop((left, top, left + side, top + side)).resize((600, 600), Image.LANCZOS)
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        dest = IMG_DIR / ("%02d.jpg" % it["no"])
        im.save(dest, "JPEG", quality=86)
        return dest.relative_to(ROOT).as_posix()
    except Exception as ex:
        print("[christmas] %d번 사진 실패: %s" % (it["no"], ex), flush=True)
        return ""


def build():
    import page
    page.generate_page()


def publish(log):
    def git(*args):
        r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        log.append("$ git " + " ".join(args) + "\n" + (r.stdout + r.stderr).strip())
        return r.returncode
    paths = ["index.html", "christmas.json", "christmas.py", "og_image.js", "page.py"]
    if IMG_DIR.exists():
        paths.append("images/christmas")
    paths += [p.relative_to(ROOT).as_posix() for p in (ROOT / "covers").glob("xmas-*.jpg")]   # 릴스 커버
    git("add", *paths)
    if git("diff", "--cached", "--quiet") == 0:
        log.append("바뀐 내용이 없어 배포를 건너뛰었어요.")
        return True
    if git("commit", "-m", "Christmas reel: 크리스마스 집들이 준비물") != 0:
        return False
    return git("push") == 0


def finish(data):
    """제출된 링크로 사진 수집 → 페이지 생성 → 배포."""
    log = []
    items = {it["no"]: it for it in data["items"]}
    if not items[3].get("link") and items[2].get("link"):
        items[3]["link"] = items[2]["link"]          # 같은 상품 (아이보리 옵션)
    old = {it["no"]: it for it in load()["items"]}
    todo = [it for it in data["items"] if it.get("link") and
            (not it.get("image") or it["link"] != old.get(it["no"], {}).get("link") or not (ROOT / it["image"]).exists())]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for it, path in zip(todo, pool.map(fetch_image, todo)):
            it["image"] = path
            log.append("%d번 사진 %s" % (it["no"], "저장" if path else "못 가져옴 (이모지로 표시)"))
    for it in data["items"]:
        if not it.get("link"):
            it["image"] = ""
    save(data)
    build()
    log.append("index.html 생성 완료")
    ok = publish(log)
    return ok, log


# ----------------------------------------------------------------- link-entry page

FORM = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>크리스마스 탭 링크 넣기</title>
<style>
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Apple SD Gothic Neo','Malgun Gothic',sans-serif;font-size:15px;line-height:22px;color:#14171c;background:#f6f1ee;word-break:keep-all;padding-bottom:110px}
main{max-width:760px;margin:0 auto;padding:28px 16px}
h1{font-size:24px;line-height:32px;margin-bottom:6px}
h1 em{font-style:normal;color:#b3261e}
.lead{color:#5b6470;margin-bottom:18px}
.reel{background:#fff;border:1px solid #e6dcd7;border-radius:12px;padding:12px 14px;margin-bottom:16px}
.reel label{font-weight:700;font-size:14px}
ul{list-style:none;display:flex;flex-direction:column;gap:10px}
li{display:grid;grid-template-columns:72px minmax(0,1fr);gap:14px;background:#fff;border:1px solid #e6dcd7;border-radius:12px;padding:12px}
li.done{border-color:#2f9461;box-shadow:inset 3px 0 0 #2f9461}
.pic{width:72px;height:72px;border-radius:10px;background:#fbedea;display:flex;align-items:center;justify-content:center;font-size:34px;overflow:hidden;position:relative}
.pic img{width:100%;height:100%;object-fit:cover}
.pic b{position:absolute;top:3px;left:3px;background:#b3261e;color:#fff;font-size:11px;line-height:18px;min-width:18px;border-radius:9px;text-align:center;padding:0 4px}
.meta{font-size:12px;font-weight:700;color:#fff;display:inline-block;border-radius:999px;padding:0 9px;margin-bottom:3px}
.nm{font-weight:600;line-height:20px}
.pt{font-size:13px;color:#5b6470;margin-bottom:6px}
.row{display:grid;grid-template-columns:minmax(0,1fr) 120px;gap:8px}
input{width:100%;font:inherit;font-size:14px;padding:8px 11px;border:1px solid #cfc6c1;border-radius:8px;background:#fdfbfa}
input:focus{outline:2px solid #14171c;outline-offset:1px}
.warn{font-size:12px;color:#b3261e;margin-top:4px;min-height:0}
footer{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid #e6dcd7;padding:12px 16px}
footer div{max-width:760px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:12px}
#go{font:inherit;font-weight:700;color:#fff;background:#b3261e;border:0;border-radius:10px;padding:13px 22px;cursor:pointer}
#go:disabled{opacity:.4;cursor:default}
.end{padding:60px 0}
.end h1{margin-bottom:10px}
.end pre{white-space:pre-wrap;font-size:12px;line-height:17px;background:#fff;border:1px solid #e6dcd7;border-radius:10px;padding:12px;margin-top:16px;color:#5b6470}
.end a{color:#b3261e;font-weight:700}
@media(max-width:560px){.row{grid-template-columns:1fr}}
</style></head><body>
<main id="main">
  <h1>🎄 <em>크리스마스 탭</em> 링크 넣기</h1>
  <p class="lead">제품마다 내 큐레이터 링크(오늘의집은 ozip.me 링크)를 붙여넣고 <b>완성하기</b>를 누르세요. 제품 사진을 가져와 sujinjung.com/hachizip 에 바로 배포합니다. 링크를 비워 두면 가격만 보이는 카드로 나와요. 입력한 내용은 자동 저장됩니다.</p>
  <div class="reel"><label for="reel">크리스마스 릴스 URL (선택 — 넣으면 탭 위에 '릴스 보기' 버튼이 생겨요)</label>
    <input id="reel" type="url" placeholder="https://www.instagram.com/reel/..."></div>
  <ul id="list"></ul>
</main>
<footer><div><span id="count"></span><button id="go">완성하기</button></div></footer>
<script>
const D = __DATA__;
const S = __STORES__;
const $ = id => document.getElementById(id);
const hostOk = (store, link) => { try { const h = new URL(link).hostname; return S[store].hosts.some(x => h === x || h.endsWith('.' + x)); } catch (e) { return false; } };
const save = () => fetch('/save', {method: 'POST', body: JSON.stringify(D)});
let timer;
const later = () => { clearTimeout(timer); timer = setTimeout(save, 400); count(); };
function count() {
  const n = D.items.filter(it => it.link).length;
  $('count').textContent = D.items.length + '개 중 ' + n + '개 링크 입력됨';
}
$('reel').value = D.reel_url || '';
$('reel').addEventListener('input', e => { D.reel_url = e.target.value.trim(); later(); });
D.items.forEach(it => {
  const st = S[it.store];
  const li = document.createElement('li');
  li.innerHTML = '<div class="pic"><b></b></div><div><span class="meta"></span><p class="nm"></p><p class="pt"></p>' +
    '<div class="row"><input type="url" class="ln"><input type="text" class="pr" placeholder="가격"></div><p class="warn"></p></div>';
  const pic = li.querySelector('.pic');
  pic.querySelector('b').textContent = it.no;
  if (it.image) { const im = document.createElement('img'); im.src = '/' + it.image + '?' + Date.now(); pic.appendChild(im); }
  else pic.appendChild(document.createTextNode(it.emoji || '🎄'));
  const meta = li.querySelector('.meta');
  meta.textContent = st.label; meta.style.background = st.color;
  li.querySelector('.nm').textContent = it.name + (it.option ? ' · ' + it.option : '');
  li.querySelector('.pt').textContent = it.point || '';
  const ln = li.querySelector('.ln'), pr = li.querySelector('.pr'), warn = li.querySelector('.warn');
  ln.placeholder = it.no === 3 ? '비워 두면 2번 링크를 같이 써요' : (it.store === 'ohouse' ? 'https://ozip.me/...' : st.label + ' 제품 페이지 링크');
  ln.value = it.link || ''; pr.value = it.price || '';
  const check = () => {
    const v = ln.value.trim();
    warn.textContent = v && !hostOk(it.store, v) ? st.label + ' 링크가 아닌 것 같아요 (그래도 저장은 돼요)' : '';
    li.classList.toggle('done', !!v);
  };
  ln.addEventListener('input', () => { it.link = ln.value.trim(); check(); later(); });
  pr.addEventListener('input', () => { it.price = pr.value.trim(); later(); });
  check();
  $('list').appendChild(li);
});
count();
$('go').addEventListener('click', async () => {
  $('go').disabled = true;
  $('go').textContent = '사진 가져오고 배포하는 중… (1~2분)';
  await save();
  let r;
  try { r = await (await fetch('/submit', {method: 'POST', body: JSON.stringify(D)})).json(); }
  catch (e) { r = {ok: false, log: ['서버와 연결이 끊겼어요: ' + e]}; }
  $('main').innerHTML = r.ok
    ? '<div class="end"><h1>🎄 완성했어요!</h1><p>1~2분 뒤 <a href="https://sujinjung.com/hachizip/#christmas" target="_blank">sujinjung.com/hachizip</a> 에 크리스마스 탭이 보여요. 링크를 고치고 싶으면 <b>python christmas.py</b> 를 다시 실행하면 돼요.</p><pre></pre></div>'
    : '<div class="end"><h1>배포가 끝나지 못했어요</h1><p>아래 기록을 AI 채팅창에 보여 주세요. 입력한 링크는 christmas.json 에 저장돼 있어요.</p><pre></pre></div>';
  document.querySelector('.end pre').textContent = r.log.join('\n\n');
  document.querySelector('footer').remove();
});
</script></body></html>
"""


def run_form():
    stores = {k: {f: v[f] for f in ("label", "color", "hosts")} for k, v in STORES.items()}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, ctype, body):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                page = FORM.replace("__DATA__", json.dumps(load(), ensure_ascii=False).replace("</", "<\\/"))
                page = page.replace("__STORES__", json.dumps(stores, ensure_ascii=False))
                return self.send(200, "text/html; charset=utf-8", page.encode("utf-8"))
            m = re.match(r"/images/christmas/(\d\d)\.jpg$", path)
            if m and (IMG_DIR / (m.group(1) + ".jpg")).exists():
                return self.send(200, "image/jpeg", (IMG_DIR / (m.group(1) + ".jpg")).read_bytes())
            self.send(404, "text/plain", b"not found")

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8"))
            if self.path == "/save":
                save(body)
                return self.send(200, "application/json", b"{}")
            if self.path == "/submit":
                print("[christmas] 제출됨 — 사진 수집·페이지 생성·배포 중...", flush=True)
                try:
                    ok, log = finish(body)
                except Exception as ex:
                    ok, log = False, ["오류: %r" % ex]
                print("\n".join(log), flush=True)
                print("[christmas] %s" % ("완료" if ok else "실패"), flush=True)
                self.send(200, "application/json", json.dumps({"ok": ok, "log": log}, ensure_ascii=False).encode("utf-8"))
                threading.Thread(target=server.shutdown, daemon=True).start()
                return
            self.send(404, "text/plain", b"not found")

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = "http://127.0.0.1:%d/" % PORT
    print("[christmas] 링크 입력 페이지: " + url, flush=True)
    if "--no-open" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()


def apply(path):
    """'크리스마스 링크 넣기' 페이지에서 제출한 내용(JSON: reel_url, items[no, link, price])을 반영하고 배포합니다."""
    sub = json.loads(Path(path).read_text(encoding="utf-8"))
    data = load()
    if sub.get("reel_url"):
        data["reel_url"] = sub["reel_url"].strip()
    by_no = {x["no"]: x for x in sub.get("items", [])}
    for it in data["items"]:
        x = by_no.get(it["no"])
        if x is not None:
            it["link"] = (x.get("link") or "").strip()
            if x.get("price"):
                it["price"] = x["price"].strip()
    ok, log = finish(data)
    print("\n".join(log))
    print("[christmas] %s" % ("완료" if ok else "실패"))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "apply":
        apply(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "build":
        build()
    else:
        run_form()
