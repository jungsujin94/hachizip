"""
page.py — index.html 생성기

products.json 에서 인스타그램 게시물(reel_url)이 연결된 제품만 골라
"릴스에 나온 그 제품" 페이지를 만듭니다.

각 제품: 손그림 스케치 + 브랜드/제품명 → 릴스 커버 + 장점 3줄 → 오늘의집 버튼
"""

import json
import re
import sys
from html import escape
from pathlib import Path

PRODUCTS_JSON = Path("products.json")
OUTPUT_HTML = Path("index.html")

# 제품이 이 개수 이상일 때만 카테고리 탭을 보여줍니다
TABS_MIN_PRODUCTS = 8


def _post(url: str):
    m = re.search(r"instagram\.com/(?:[^/]+/)?(reels?|p|tv)/([A-Za-z0-9_-]+)", url or "")
    if not m:
        return None, None
    return ("p" if m.group(1) == "p" else "reel"), m.group(2)


def visible_products(products: list) -> list:
    """릴스·커버·오늘의집 링크가 모두 있는 제품만, 최신 릴스 순."""
    out = [p for p in products
           if p.get("reel_url") and p.get("ohouse_url") and p.get("cover")]
    out.sort(key=lambda p: p.get("reel_date", ""), reverse=True)
    return out


def build_pick(p: dict) -> str:
    kind, code = _post(p["reel_url"])
    name = escape(p.get("name_ko", ""))
    price = escape(p.get("ohouse_price", ""))
    link = escape(p.get("ohouse_share_url") or p["ohouse_url"], quote=True)
    mark = '<span class="play"></span>' if kind == "reel" else '<span class="stack"></span>'
    action = "릴스 재생" if kind == "reel" else "사진 보기"
    fill = " sketch--fill" if p.get("image_fill") else ""
    sketch = (f'<span class="sketch{fill}"><img src="{escape(p["image"])}" alt="" loading="lazy"></span>'
              if p.get("image") else "")

    return f"""      <article class="pick" data-category="{escape(p.get('category', '기타'))}">
        <button class="reel" data-kind="{kind}" data-code="{code}" data-link="{link}" data-price="{price}" aria-label="{name} {action}">
          <img src="{escape(p['cover'])}" alt="" loading="lazy">
          {mark}
          {sketch}
        </button>
        <a class="buy" href="{link}" target="_blank" rel="noopener sponsored" aria-label="{name} 오늘의집에서 보기 {price}">
          <span class="buy-brand"><img src="images/todayhouse_nobg.png" alt=""></span>
          <span class="buy-go">에서 보기</span>
          <b>{price}</b>
        </a>
      </article>"""


def build_tabs(products: list) -> str:
    if len(products) < TABS_MIN_PRODUCTS:
        return ""
    counts = {}
    for p in products:
        c = p.get("category", "기타")
        counts[c] = counts.get(c, 0) + 1
    tabs = [f'<button class="tab active" data-filter="전체">전체 <span>{len(products)}</span></button>']
    for c, n in counts.items():
        tabs.append(f'<button class="tab" data-filter="{escape(c)}">{escape(c)} <span>{n}</span></button>')
    return '    <div class="tabs">\n      ' + "\n      ".join(tabs) + "\n    </div>\n"


CSS = """
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    /* 인스타그램과 같은 흰 바탕·시스템 글꼴 위에,
       hachizip 릴스에서 가장 많이 나오는 색(하치 털 · 원목 가구의 캐러멜 브라운)을 입혔습니다. */
    :root {
      --bg: #FFFFFF;
      --text: #000000;
      --text-2: #737373;         /* 인스타그램 보조 텍스트 */
      --line: #DBDBDB;           /* 인스타그램 구분선 */
      --brand: #B0703C;          /* 캐러멜 브라운 */
      --brand-deep: #875A3A;
      --brand-tint: #F6EFE8;
      --ohouse: #469DF5;         /* 오늘의집 브랜드 블루 */
      --ohouse-ink: #0B2545;
    }

    body {
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial,
                   'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
      font-size: 14px;
      line-height: 18px;
      color: var(--text);
      background: var(--bg);
      word-break: keep-all;
      overflow-wrap: break-word;
      -webkit-font-smoothing: antialiased;
    }

    :focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }

    /* 인스타그램 프로필 헤더와 같은 구성 */
    .top { border-bottom: 1px solid var(--line); }
    .top-in {
      max-width: 935px;
      margin: 0 auto;
      padding: 36px 20px 32px;
      display: flex;
      align-items: center;
      gap: 56px;
    }
    .avatar {
      flex: none;
      width: 150px;
      height: 150px;
      margin-left: 36px;
      border-radius: 50%;
      padding: 4px;
      background: var(--bg);
      box-shadow: 0 0 0 3px var(--brand);
    }
    .avatar img {
      width: 100%;
      height: 100%;
      border-radius: 50%;
      object-fit: cover;
      display: block;
    }
    h1 { font-size: 28px; line-height: 32px; font-weight: 700; margin-bottom: 12px; }
    /* 오늘의집 큐레이터 배지: 집 모양 + 체크, 오늘의집 블루 */
    .role {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      margin-bottom: 12px;
      padding: 4px 12px 4px 5px;
      border-radius: 999px;
      background: #E8F3FE;
      color: var(--ohouse-ink);
      font-size: 14px;
      line-height: 18px;
      font-weight: 600;
    }
    .role svg { width: 22px; height: 22px; flex: none; }
    .bio-name { font-size: 16px; line-height: 20px; margin-bottom: 12px; }
    .stats { font-size: 16px; line-height: 20px; margin-bottom: 14px; }
    .stats b { font-weight: 600; }
    .handle {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 16px;
      line-height: 20px;
      font-weight: 600;
      color: var(--brand-deep);
      text-decoration: none;
    }
    .handle svg { width: 18px; height: 18px; }
    .handle:hover { text-decoration: underline; }

    .wrap { max-width: 935px; margin: 0 auto; padding: 0 20px 56px; }

    .disclosure { font-size: 12px; line-height: 16px; color: var(--text-2); padding: 14px 0 6px; }

    .tabs { display: flex; flex-wrap: wrap; gap: 8px; padding: 10px 0 4px; }
    .tab {
      font: inherit;
      font-weight: 600;
      color: var(--text);
      background: #EFEFEF;
      border: 0;
      border-radius: 8px;
      padding: 7px 16px;
      cursor: pointer;
      flex-shrink: 0;
    }
    .tab span { font-weight: 400; color: var(--text-2); margin-left: 2px; }
    .tab.active { background: var(--brand); color: #fff; }
    .tab.active span { color: rgba(255,255,255,.8); }

    /* 인스타그램 그리드처럼 3열 */
    .feed {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 28px 20px;
      padding-top: 14px;
    }

    .pick { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
    .pick.hidden { display: none; }

    /* 릴스 커버 */
    .reel {
      position: relative;
      aspect-ratio: 9 / 16;
      border: 0;
      border-radius: 8px;
      overflow: hidden;
      background: var(--brand-tint);
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .reel > img { width: 100%; height: 100%; object-fit: cover; display: block; }

    /* 커버 모서리의 손그림 스케치: 어떤 제품인지 알려줍니다 */
    .sketch {
      position: absolute;
      right: 8px;
      top: 8px;
      width: 30%;
      aspect-ratio: 1;
      border-radius: 50%;
      background: #fff;
      box-shadow: 0 0 0 2px var(--brand), 0 2px 8px rgba(0,0,0,.25);
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }
    .sketch img { width: 78%; height: 78%; object-fit: contain; display: block; }
    .sketch--fill img { width: 100%; height: 100%; object-fit: cover; }
    .play {
      position: absolute;
      width: 48px;
      height: 48px;
      border-radius: 50%;
      background: var(--brand);
      display: flex;
      align-items: center;
      justify-content: center;
      transition: scale .15s ease;
    }
    .play::before {
      content: '';
      margin-left: 4px;
      border-style: solid;
      border-width: 8px 0 8px 14px;
      border-color: transparent transparent transparent #fff;
    }
    .reel:hover .play { scale: 1.08; }
    .stack {                     /* 사진 여러 장 게시물 */
      position: absolute;
      top: 10px;
      left: 14px;
      width: 18px;
      height: 18px;
      border: 2px solid #fff;
      border-radius: 4px;
      box-shadow: -4px 4px 0 -2px var(--brand), -4px 4px 0 0 #fff;
    }

    /* 오늘의집 버튼 */
    .buy {
      display: flex;
      align-items: center;
      gap: 8px;
      min-height: 44px;
      background: var(--ohouse);
      color: var(--ohouse-ink);
      border-radius: 8px;
      padding: 6px 14px 6px 6px;
      text-decoration: none;
      white-space: nowrap;
      font-weight: 600;
      transition: background .15s ease;
    }
    .buy:hover { background: #3690EC; }
    .buy-brand { flex: none; background: #fff; border-radius: 6px; padding: 7px 9px 7px 7px; display: flex; }
    .buy-brand img { height: 18px; width: auto; display: block; }
    .buy b { margin-left: auto; font-size: 15px; font-weight: 700; }

    .empty { padding: 40px 0; color: var(--text-2); }

    /* 릴스 플레이어 */
    .modal {
      position: fixed;
      inset: 0;
      z-index: 10;
      background: rgba(0,0,0,.72);
      display: none;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 10px;
      padding: 56px 12px 14px;
    }
    .modal.open { display: flex; }
    .player {
      width: min(100%, 400px);
      flex: 1;
      min-height: 0;
      max-height: 760px;
      border: 0;
      border-radius: 8px;
      background: #fff;
    }
    .modal .buy { width: min(100%, 400px); flex: none; }
    .close {
      position: absolute;
      top: 8px;
      right: 10px;
      width: 40px;
      height: 40px;
      border: 0;
      background: none;
      color: #fff;
      font-size: 24px;
      cursor: pointer;
    }

    @media (max-width: 860px) {
      .buy-go { display: none; }
    }

    @media (max-width: 640px) {
      .top-in { padding: 20px 16px; gap: 20px; }
      .avatar { width: 84px; height: 84px; margin-left: 0; padding: 3px; box-shadow: 0 0 0 2px var(--brand); }
      h1 { font-size: 20px; line-height: 24px; margin-bottom: 6px; }
      .bio-name, .stats, .handle { font-size: 14px; line-height: 18px; }
      .role { font-size: 13px; margin-bottom: 8px; padding: 3px 10px 3px 4px; }
      .role svg { width: 20px; height: 20px; }
      .bio-name { margin-bottom: 6px; }
      .stats { margin-bottom: 8px; }
      .handle svg { width: 16px; height: 16px; }
      .wrap { padding: 0 8px 40px; }
      .disclosure { padding-left: 8px; padding-right: 8px; }
      .tabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -8px; padding: 10px 16px 4px; }
      .tabs::-webkit-scrollbar { display: none; }

      .feed { gap: 16px 6px; padding-top: 10px; }
      .pick { gap: 6px; }
      .reel { border-radius: 6px; }
      .sketch { right: 5px; top: 5px; width: 36%; box-shadow: 0 0 0 1.5px var(--brand), 0 1px 5px rgba(0,0,0,.25); }
      .play { width: 36px; height: 36px; }
      .play::before { margin-left: 3px; border-width: 6px 0 6px 11px; }

      /* 좁은 칸에서는 로고 위, 가격 아래 */
      .buy { flex-direction: column; gap: 4px; min-height: 0; padding: 6px 4px 7px; border-radius: 6px; }
      .buy-brand { padding: 4px 7px 4px 5px; border-radius: 5px; }
      .buy-brand img { height: 13px; }
      .buy b { margin-left: 0; font-size: 12px; line-height: 14px; }
    }
"""

JS = """
    const modal = document.getElementById('modal');
    const player = document.getElementById('player');
    const mBuy = document.getElementById('m-buy');
    const mPrice = document.getElementById('m-price');

    function closeModal() {
      modal.classList.remove('open');
      player.src = 'about:blank';       // 영상 재생을 멈춥니다
    }

    document.querySelectorAll('.reel').forEach(reel => {
      reel.addEventListener('click', () => {
        const d = reel.dataset;
        player.src = 'https://www.instagram.com/' + d.kind + '/' + d.code + '/embed/';
        mBuy.href = d.link;
        mPrice.textContent = d.price;
        modal.classList.add('open');
      });
    });

    document.getElementById('close').addEventListener('click', closeModal);
    modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

    document.querySelectorAll('.tab').forEach(tab => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
        tab.classList.add('active');
        const f = tab.dataset.filter;
        document.querySelectorAll('.pick').forEach(p => {
          p.classList.toggle('hidden', f !== '전체' && p.dataset.category !== f);
        });
      });
    });
"""


def generate_html(products: list) -> str:
    picks = visible_products(products)
    if picks:
        feed = '    <div class="feed">\n' + "\n".join(build_pick(p) for p in picks) + "\n    </div>"
    else:
        feed = '    <p class="empty">아직 올라온 제품이 없어요.</p>'

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>hachizip products</title>
  <meta name="description" content="하치집 릴스에 나온 제품을 오늘의집에서 바로 확인하세요.">
  <style>{CSS}  </style>
</head>
<body>
  <header class="top">
    <div class="top-in">
      <span class="avatar"><img src="images/hachi_avatar.jpg" alt="하치"></span>
      <div>
        <h1>hachizip products</h1>
        <p class="role">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.2c.7 0 1.4.25 1.95.7l6.3 5.2c.7.57 1.1 1.42 1.1 2.32v7.38a3.2 3.2 0 0 1-3.2 3.2H5.85a3.2 3.2 0 0 1-3.2-3.2v-7.38c0-.9.4-1.75 1.1-2.32l6.3-5.2c.55-.45 1.25-.7 1.95-.7z" fill="#469DF5"/><path d="M8.2 12.9l2.7 2.7 5-5.3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          오늘의집 큐레이터
        </p>
        <p class="bio-name">하치집 | 홈오피스 꾸미기 • 인테리어 • vlog</p>
        <p class="stats"><b>{len(picks)}</b> products</p>
        <a class="handle" href="https://www.instagram.com/hachizip/" target="_blank" rel="noopener">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>
          hachizip
        </a>
      </div>
    </div>
  </header>

  <main class="wrap">
    <p class="disclosure">이 포스팅은 오늘의집 큐레이터 활동의 일환으로, 구매시 이에 따른 일정액의 수수료를 제공받습니다.</p>
{build_tabs(picks)}{feed}
  </main>

  <div class="modal" id="modal">
    <button class="close" id="close" aria-label="닫기">✕</button>
    <iframe class="player" id="player" title="인스타그램 게시물" allow="autoplay; encrypted-media; fullscreen" src="about:blank"></iframe>
    <a class="buy" id="m-buy" href="#" target="_blank" rel="noopener sponsored">
      <span class="buy-brand"><img src="images/todayhouse_nobg.png" alt="오늘의집"></span>
      <span class="buy-go">에서 보기</span>
      <b id="m-price"></b>
    </a>
  </div>

  <script>{JS}  </script>
</body>
</html>
"""


def generate_page(products: list = None):
    if products is None:
        if not PRODUCTS_JSON.exists():
            print("[page] products.json이 없습니다.")
            return
        with open(PRODUCTS_JSON, encoding="utf-8") as f:
            products = json.load(f)

    OUTPUT_HTML.write_text(generate_html(products), encoding="utf-8")
    shown = len(visible_products(products))
    print(f"[page] index.html 생성 완료 (릴스 연결 {shown}개 / 전체 {len(products)}개)")


def main():
    generate_page()


if __name__ == "__main__":
    main()
