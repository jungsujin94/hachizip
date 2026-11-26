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
    """게시물·커버·오늘의집 링크가 모두 있는 것만, 최신 게시물 순.

    제품 하나에 게시물이 여러 개면(릴스 + 사진 게시물 등) 게시물마다 한 칸씩 나옵니다.
    추가 게시물은 제품의 "posts": [{"url", "cover", "date"}] 에 들어 있습니다.
    """
    out = []
    for p in products:
        if not p.get("ohouse_url"):
            continue
        if p.get("reel_url") and p.get("cover"):
            out.append(p)
        for extra in p.get("posts", []):
            if extra.get("url") and extra.get("cover"):
                out.append({**p, "reel_url": extra["url"], "cover": extra["cover"],
                            "reel_date": extra.get("date", "")})
    out.sort(key=lambda p: p.get("reel_date", ""), reverse=True)
    # 같은 제품은 형식(게시물 / 릴스)마다 최신 것 하나만 보여줍니다
    seen, unique = set(), []
    for p in out:
        key = (p["slug"], _post(p["reel_url"])[0])
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


ICON_POSTS = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">'
              '<rect x="3" y="3" width="18" height="18" rx="1.5"/><path d="M9 3v18M15 3v18M3 9h18M3 15h18"/></svg>')
ICON_REELS = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true">'
              '<rect x="3" y="3" width="18" height="18" rx="5"/><path d="M3 8.5h18M8 3l3 5.5M14 3l3 5.5"/>'
              '<path d="M10 12.2v5l4.5-2.5z" fill="currentColor" stroke="none"/></svg>')


def build_types(picks: list) -> str:
    """인스타그램 프로필처럼 맨 위에서 게시물 / 릴스를 나눕니다."""
    n_post = sum(1 for p in picks if _post(p["reel_url"])[0] == "p")
    n_reel = len(picks) - n_post
    first = "p" if n_post > n_reel else "reel"      # 더 많은 쪽을 먼저 보여줍니다

    def tab(kind, icon, label, n):
        active = " active" if kind == first else ""
        return (f'<button class="type{active}" data-type="{kind}" aria-label="{label} {n}개">'
                f'{icon}<span>{label}</span><i>{n}</i></button>')

    return ('    <nav class="types">\n      '
            + tab("p", ICON_POSTS, "게시물", n_post) + "\n      "
            + tab("reel", ICON_REELS, "릴스", n_reel) + "\n    </nav>\n")


def build_pick(p: dict) -> str:
    kind, code = _post(p["reel_url"])
    name = escape(p.get("name_ko", ""))
    price = escape(p.get("ohouse_price", ""))
    link = escape(p.get("ohouse_share_url") or p["ohouse_url"], quote=True)
    mark = '<span class="play"></span>' if kind == "reel" else '<span class="stack"></span>'
    action = "릴스 재생" if kind == "reel" else "사진 보기"
    fill = " buy-thumb--fill" if p.get("image_fill") else ""
    image = escape(p.get("image", ""), quote=True)
    thumb = (f'<span class="buy-thumb{fill}"><img src="{image}" alt="" loading="lazy"></span>'
             if image else '<span class="buy-thumb"></span>')

    return f"""      <article class="pick" data-type="{kind}" data-category="{escape(p.get('category', '기타'))}">
        <button class="reel" data-kind="{kind}" data-code="{code}" data-link="{link}" data-price="{price}" data-name="{name}" data-thumb="{image}" data-fill="{1 if fill else 0}" aria-label="{name} {action}">
          <img src="{escape(p['cover'])}" alt="" loading="lazy">
          {mark}
        </button>
        <a class="buy" href="{link}" target="_blank" rel="noopener sponsored" aria-label="{name} 오늘의집에서 보기 {price}">
          {thumb}
          <span class="buy-text">
            <span class="buy-name">{name}</span>
            <span class="buy-price"><img src="images/ohouse_icon.png" alt="오늘의집"><b>{price}</b></span>
          </span>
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

    /* 인스타그램과 같은 구성·시스템 글꼴에,
       hachizip 릴스에서 가장 많이 나오는 색(하치 털 · 원목 가구 · 따뜻한 햇빛)을 바탕색으로 입혔습니다. */
    :root {
      --bg: #EBDCC6;                /* 따뜻한 오트 베이지 */
      --card: #FFFAF2;
      --text: #000000;
      --text-2: #75644F;
      --line: #D6C2A6;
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
      box-shadow: 0 0 0 3px #DBDFE4;    /* 인스타그램 프로필과 같은 회색 테두리 */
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
      background: var(--card);
      color: var(--text);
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

    /* 인스타그램 프로필의 게시물 / 릴스 탭 */
    .types { display: flex; justify-content: center; gap: 72px; border-bottom: 1px solid var(--line); }
    .type {
      display: flex;
      align-items: center;
      gap: 7px;
      font: inherit;
      font-weight: 600;
      color: var(--text-2);
      background: none;
      border: 0;
      border-bottom: 2px solid transparent;
      margin-bottom: -1px;
      padding: 14px 6px 12px;
      cursor: pointer;
    }
    .type svg { width: 22px; height: 22px; }
    .type i { font-style: normal; font-weight: 400; }
    .type.active { color: var(--text); border-bottom-color: var(--text); }

    .disclosure { font-size: 12px; line-height: 16px; color: var(--text-2); padding: 14px 0 6px; }

    .tabs { display: flex; flex-wrap: wrap; gap: 8px; padding: 10px 0 4px; }
    .tab {
      font: inherit;
      font-weight: 600;
      color: var(--text);
      background: #DFCDB3;
      border: 0;
      border-radius: 8px;
      padding: 7px 16px;
      cursor: pointer;
      flex-shrink: 0;
    }
    .tab span { font-weight: 400; color: var(--text-2); margin-left: 2px; }
    .tab.active { background: var(--brand); color: #fff; }
    .tab.active span { color: rgba(255,255,255,.8); }
    .tab.hidden { display: none; }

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
    .reel[data-kind="p"] { aspect-ratio: 4 / 5; }     /* 사진 게시물은 인스타그램 피드 비율 */
    .reel > img { width: 100%; height: 100%; object-fit: cover; display: block; }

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
      right: 10px;
      width: 18px;
      height: 18px;
      border: 2px solid #fff;
      border-radius: 4px;
      box-shadow: -4px 4px 0 -2px var(--brand), -4px 4px 0 0 #fff;
    }

    /* 구매 카드: 제품 스케치 + 이름 + 오늘의집 앱 아이콘과 가격 */
    .buy {
      display: grid;
      grid-template-columns: 60px minmax(0, 1fr);
      column-gap: 12px;
      align-items: center;
      min-height: 78px;
      padding: 8px 12px 8px 8px;
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 10px;
      color: var(--text);
      text-decoration: none;
      transition: border-color .15s ease, box-shadow .15s ease;
    }
    .buy:hover { border-color: var(--brand); box-shadow: 0 2px 10px rgba(135, 90, 58, .18); }
    .buy-thumb {
      width: 60px;
      height: 60px;
      border-radius: 8px;
      background: #fff;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: hidden;
    }
    .buy-thumb img { width: 86%; height: 86%; object-fit: contain; display: block; }
    .buy-thumb--fill img { width: 100%; height: 100%; object-fit: cover; }
    .buy-text { display: flex; flex-direction: column; gap: 5px; min-width: 0; }
    .buy-name {
      font-size: 13px;
      line-height: 17px;
      font-weight: 600;
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 2;
      overflow: hidden;
    }
    .buy-price { display: flex; align-items: center; gap: 6px; }
    .buy-price img { width: 17px; height: 17px; flex: none; display: block; }
    .buy-price b { font-size: 16px; line-height: 20px; font-weight: 700; }
    .buy-price::after { content: '›'; margin-left: auto; font-size: 20px; line-height: 20px; color: var(--brand); }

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

    @media (max-width: 640px) {
      .top-in { padding: 20px 16px; gap: 20px; }
      .avatar { width: 84px; height: 84px; margin-left: 0; padding: 3px; box-shadow: 0 0 0 2px #DBDFE4; }
      h1 { font-size: 20px; line-height: 24px; margin-bottom: 6px; }
      .bio-name, .stats, .handle { font-size: 14px; line-height: 18px; }
      .role { font-size: 13px; margin-bottom: 8px; padding: 3px 10px 3px 4px; }
      .role svg { width: 20px; height: 20px; }
      .bio-name { margin-bottom: 6px; }
      .stats { margin-bottom: 8px; }
      .handle svg { width: 16px; height: 16px; }
      .wrap { padding: 0 8px 40px; }
      .types { gap: 0; margin: 0 -8px; }
      .type { flex: 1; justify-content: center; padding: 12px 6px 10px; }
      /* 인스타그램 프로필의 게시물 / 릴스 탭 */
    .types { display: flex; justify-content: center; gap: 72px; border-bottom: 1px solid var(--line); }
    .type {
      display: flex;
      align-items: center;
      gap: 7px;
      font: inherit;
      font-weight: 600;
      color: var(--text-2);
      background: none;
      border: 0;
      border-bottom: 2px solid transparent;
      margin-bottom: -1px;
      padding: 14px 6px 12px;
      cursor: pointer;
    }
    .type svg { width: 22px; height: 22px; }
    .type i { font-style: normal; font-weight: 400; }
    .type.active { color: var(--text); border-bottom-color: var(--text); }

    .disclosure { padding-left: 8px; padding-right: 8px; }
      .tabs { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: 0 -8px; padding: 10px 16px 4px; }
      .tabs::-webkit-scrollbar { display: none; }

      .feed { gap: 16px 6px; padding-top: 10px; }
      .pick { gap: 6px; }
      .reel { border-radius: 6px; }
      .play { width: 36px; height: 36px; }
      .play::before { margin-left: 3px; border-width: 6px 0 6px 11px; }

      .buy { grid-template-columns: 34px minmax(0, 1fr); column-gap: 6px; min-height: 0; padding: 6px; border-radius: 8px; align-items: start; }
      .buy-thumb { width: 34px; height: 34px; border-radius: 6px; }
      .buy-text { display: contents; }
      .buy-name { align-self: center; }
      .buy-price { grid-column: 1 / -1; margin-top: 5px; }
      .buy-name { font-size: 11px; line-height: 14px; }
      .buy-price { gap: 4px; }
      .buy-price img { width: 13px; height: 13px; }
      .buy-price b { font-size: 12px; line-height: 16px; }
      .buy-price::after { display: none; }
      .modal .buy { grid-template-columns: 52px minmax(0, 1fr); column-gap: 10px; padding: 8px 12px 8px 8px; align-items: center; }
      .modal .buy-thumb { width: 52px; height: 52px; }
      .modal .buy-text { display: flex; gap: 4px; }
      .modal .buy-price { grid-column: auto; margin-top: 0; }
      .modal .buy-name { font-size: 13px; line-height: 17px; align-self: auto; }
      .modal .buy-price img { width: 16px; height: 16px; }
      .modal .buy-price b { font-size: 15px; line-height: 19px; }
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
        document.getElementById('m-name').textContent = d.name;
        document.getElementById('m-img').src = d.thumb;
        document.getElementById('m-thumb').classList.toggle('buy-thumb--fill', d.fill === '1');
        modal.classList.add('open');
      });
    });

    document.getElementById('close').addEventListener('click', closeModal);
    modal.addEventListener('click', e => { if (e.target === modal) closeModal(); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

    const view = {
      type: (document.querySelector('.type.active') || {dataset: {}}).dataset.type,
      cat: '전체',
    };

    function applyView() {
      const picks = [...document.querySelectorAll('.pick')];
      const ofType = picks.filter(p => p.dataset.type === view.type);
      // 지금 탭에 없는 분류는 숨기고, 개수를 다시 셉니다
      document.querySelectorAll('.tab').forEach(t => {
        const f = t.dataset.filter;
        const n = f === '전체' ? ofType.length : ofType.filter(p => p.dataset.category === f).length;
        t.querySelector('span').textContent = n;
        t.classList.toggle('hidden', f !== '전체' && n === 0);
        if (f === view.cat && n === 0) view.cat = '전체';
      });
      document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.filter === view.cat));
      document.querySelectorAll('.type').forEach(t => t.classList.toggle('active', t.dataset.type === view.type));
      picks.forEach(p => {
        const show = p.dataset.type === view.type && (view.cat === '전체' || p.dataset.category === view.cat);
        p.classList.toggle('hidden', !show);
      });
      const none = document.getElementById('none');
      if (none) none.hidden = ofType.length > 0;
    }

    document.querySelectorAll('.type').forEach(t => {
      t.addEventListener('click', () => { view.type = t.dataset.type; view.cat = '전체'; applyView(); });
    });
    document.querySelectorAll('.tab').forEach(t => {
      t.addEventListener('click', () => { view.cat = t.dataset.filter; applyView(); });
    });
    applyView();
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
      <span class="avatar"><img src="images/hachizip_profile.jpg" alt="hachizip 프로필 사진"></span>
      <div>
        <h1>hachizip products</h1>
        <p class="role">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.2c.7 0 1.4.25 1.95.7l6.3 5.2c.7.57 1.1 1.42 1.1 2.32v7.38a3.2 3.2 0 0 1-3.2 3.2H5.85a3.2 3.2 0 0 1-3.2-3.2v-7.38c0-.9.4-1.75 1.1-2.32l6.3-5.2c.55-.45 1.25-.7 1.95-.7z" fill="#469DF5"/><path d="M8.2 12.9l2.7 2.7 5-5.3" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          오늘의집 큐레이터
        </p>
        <p class="bio-name">하치집 | 홈오피스 꾸미기 • 인테리어 • vlog</p>
        <p class="stats"><b>{len({p["slug"] for p in picks})}</b> products</p>
        <a class="handle" href="https://www.instagram.com/hachizip/" target="_blank" rel="noopener">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none"/></svg>
          hachizip
        </a>
      </div>
    </div>
  </header>

  <main class="wrap">
{build_types(picks)}    <p class="disclosure">이 포스팅은 오늘의집 큐레이터 활동의 일환으로, 구매시 이에 따른 일정액의 수수료를 제공받습니다.</p>
{build_tabs(picks)}{feed}
    <p class="empty" id="none" hidden>아직 올라온 제품이 없어요.</p>
  </main>

  <div class="modal" id="modal">
    <button class="close" id="close" aria-label="닫기">✕</button>
    <iframe class="player" id="player" title="인스타그램 게시물" allow="autoplay; encrypted-media; fullscreen" src="about:blank"></iframe>
    <a class="buy" id="m-buy" href="#" target="_blank" rel="noopener sponsored">
      <span class="buy-thumb" id="m-thumb"><img id="m-img" src="" alt=""></span>
      <span class="buy-text">
        <span class="buy-name" id="m-name"></span>
        <span class="buy-price"><img src="images/ohouse_icon.png" alt="오늘의집"><b id="m-price"></b></span>
      </span>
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
    print(f"[page] index.html 생성 완료 (게시물 {shown}칸 / 제품 {len(products)}개)")


def main():
    generate_page()


if __name__ == "__main__":
    main()
