"""
reel.py — 인스타그램 게시물(릴스/사진)을 제품에 연결

Usage:
  python reel.py SLUG https://www.instagram.com/reel/XXXXXXXX/

기존 products.json 제품에 릴스를 붙입니다:
  1) 릴스 커버 이미지를 covers/{slug}.jpg 로 저장
  2) index.html 재생성
"""

import html as html_lib
import json
import re
import sys
from datetime import date
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

COVERS_DIR = Path("covers")
PRODUCTS_JSON = Path("products.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")


def parse_post(url: str):
    """인스타그램 URL → (kind, code). kind 는 'reel' 또는 'p'."""
    m = re.search(r"instagram\.com/(?:[^/]+/)?(reels?|p|tv)/([A-Za-z0-9_-]+)", url)
    if not m:
        raise ValueError(f"인스타그램 게시물 URL이 아닙니다: {url}")
    kind = "p" if m.group(1) == "p" else "reel"
    return kind, m.group(2)


def canonical_url(url: str) -> str:
    kind, code = parse_post(url)
    return f"https://www.instagram.com/{kind}/{code}/"


def fetch_cover(url: str, slug: str):
    """커버 이미지를 covers/{slug}.jpg 로 저장. 실패하면 None."""
    _, code = parse_post(url)
    try:
        r = requests.get(f"https://www.instagram.com/p/{code}/media/?size=l",
                         headers={"User-Agent": UA}, timeout=25)
        r.raise_for_status()
        if "image" not in r.headers.get("content-type", ""):
            raise RuntimeError("이미지가 아닌 응답")
        img = Image.open(BytesIO(r.content)).convert("RGB")
        img.thumbnail((720, 1280))
        COVERS_DIR.mkdir(exist_ok=True)
        dest = COVERS_DIR / f"{slug}.jpg"
        img.save(dest, "JPEG", quality=84, optimize=True)
        print(f"[reel] 커버 저장: {dest} {img.size}")
        return dest.as_posix()
    except Exception as e:
        print(f"[reel] 커버를 가져오지 못했습니다 ({e}). "
              f"covers/{slug}.jpg 에 직접 넣어도 됩니다.")
        return None


def fetch_caption(url: str) -> str:
    """로그인 없이 읽을 수 있는 범위에서 캡션을 가져옵니다. 실패하면 빈 문자열."""
    kind, code = parse_post(url)
    try:
        r = requests.get(f"https://www.instagram.com/{kind}/{code}/embed/captioned/",
                         headers={"User-Agent": UA}, timeout=25)
        t = r.text
        m = re.search(r'class="Caption"[^>]*>(.*?)<div class="CaptionComments"', t, re.S)
        if m:
            text = re.sub(r"<br\s*/?>", "\n", m.group(1))
            text = html_lib.unescape(re.sub(r"<[^>]+>", "", text)).strip()
            return re.sub(r"^hachizip\s*", "", text)
        m = re.search(r'\\"caption\\":\{[^}]*?\\"text\\":\\"(.*?)\\"[,}]', t)
        if m:
            raw = m.group(1).encode().decode("unicode_escape")
            return raw.encode("utf-16", "surrogatepass").decode("utf-16").strip()
    except Exception as e:
        print(f"[reel] 캡션을 가져오지 못했습니다 ({e})")
    return ""


def attach(product: dict, reel_url: str, scraped: dict = None, note: str = "") -> dict:
    """product dict 에 reel_url / cover / benefits / reel_date 를 채웁니다.
    note: 릴스에서 이 제품에 대해 한 말 (캡션을 읽지 못할 때 장점의 근거로 사용)."""
    product["reel_url"] = canonical_url(reel_url)
    cover = fetch_cover(reel_url, product["slug"])
    if cover:
        product["cover"] = cover
    if note:
        product["reel_note"] = note
    product.setdefault("reel_date", date.today().isoformat())
    return product


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    slug, reel_url = sys.argv[1], sys.argv[2]

    products = json.loads(PRODUCTS_JSON.read_text(encoding="utf-8"))
    product = next((p for p in products if p["slug"] == slug), None)
    if not product:
        print(f"[reel] products.json 에 '{slug}' 가 없습니다.")
        sys.exit(1)

    attach(product, reel_url)
    PRODUCTS_JSON.write_text(json.dumps(products, ensure_ascii=False, indent=2),
                             encoding="utf-8")

    from page import generate_page
    generate_page(products)
    print("[reel] 완료 → index.html")


if __name__ == "__main__":
    main()
