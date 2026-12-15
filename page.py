"""
page.py — index.html 생성기

products.json 에서 인스타그램 게시물이 연결된 제품만 골라 hachizip products 페이지를 만듭니다.
화면 모양은 template.py (sujinjung.com/ggultip1 에서 나눠주는 것과 같은 템플릿)를 그대로 씁니다.

스토어 링크:
  오늘의집  → "ohouse_share_url" (없으면 "ohouse_url"), 가격 "ohouse_price"
  쿠팡/네이버 → "stores": {"coupang": {"url": "...", "price": "..."}, "naver": {"url": "...", "price": "..."}}
"""

import json
import re
from pathlib import Path

import template

PRODUCTS_JSON = Path("products.json")
OUTPUT_HTML = Path("index.html")
MODE = "mix"          # 여러 스토어를 함께 보여주는 회색 테마
USERNAME = "hachizip"
BIO_NAME = "하치집 | 홈오피스 꾸미기 • 인테리어 • vlog"
AVATAR = "images/hachizip_profile.jpg"
CREDIT = re.compile(r'<p class="credit">.*?</p>\n', re.S)


def _post(url: str):
    m = re.search(r"instagram\.com/(?:[^/]+/)?(reels?|p|tv)/([A-Za-z0-9_-]+)", url or "")
    if not m:
        return None, None
    return ("p" if m.group(1) == "p" else "reel"), m.group(2)


def store_links(p: dict) -> list:
    """제품 하나의 스토어별 링크: [{"store", "link", "price"}]"""
    out = []
    link = p.get("ohouse_share_url") or p.get("ohouse_url")
    if link:
        out.append({"store": "ohouse", "link": link, "price": p.get("ohouse_price", "")})
    for store in ("coupang", "naver"):
        extra = (p.get("stores") or {}).get(store) or {}
        if extra.get("url"):
            out.append({"store": store, "link": extra["url"], "price": extra.get("price", "")})
    return out


def visible_products(products: list) -> list:
    """게시물·커버·스토어 링크가 모두 있는 것만, 최신 게시물 순.

    제품 하나에 게시물이 여러 개면(릴스 + 사진 게시물 등) 게시물마다 한 칸씩 나옵니다.
    추가 게시물은 제품의 "posts": [{"url", "cover", "date"}] 에 들어 있습니다.
    """
    out = []
    for p in products:
        if not store_links(p):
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


def generate_html(products: list) -> str:
    tiles = []
    for p in visible_products(products):
        kind, code = _post(p["reel_url"])
        tiles.append({"kind": kind, "code": code, "cover": p["cover"], "name": p.get("name_ko", ""),
                      "thumb": p.get("image", ""), "fit": not p.get("image_fill"),
                      "category": p.get("category", "기타"), "stores": store_links(p)})
    html = template.render(USERNAME, BIO_NAME, AVATAR, tiles, MODE)
    html = CREDIT.sub("", html)          # 내 페이지에는 템플릿 출처 문구를 넣지 않습니다
    import christmas                     # 크리스마스 탭 (christmas.json 이 있을 때만)
    return christmas.inject(html)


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
