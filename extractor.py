"""
extractor.py — Claude API로 제품 메타 추출
scraper.js 결과에서 slug, 정제된 이름, 카테고리를 추출.
"""

import json
import os
import re
import anthropic
from dotenv import load_dotenv

load_dotenv()

CATEGORIES = ["소파", "침대", "테이블", "조명", "수납", "의자", "거울", "러그", "커튼", "기타"]

SYSTEM_PROMPT = """You are a product catalog assistant for a Korean furniture/home decor website.
Given raw scraped product data, return a clean JSON object with:
- slug: URL-safe English slug (lowercase, hyphens, max 6 words, descriptive)
- name_ko: cleaned Korean product name (remove store name, parenthetical notes, excess whitespace)
- name_en: short English product name or description (3-7 words, natural English)
- category: one of [소파, 침대, 테이블, 조명, 수납, 의자, 거울, 러그, 커튼, 기타]

Return ONLY valid JSON, no other text."""

USER_PROMPT_TEMPLATE = """Product data:
name: {name}
brand: {brand}
price: {price}
description: {description}

Return JSON with slug, name_ko, name_en, category."""


def extract_product_meta(scraped: dict) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.")

    client = anthropic.Anthropic(api_key=api_key)

    prompt = USER_PROMPT_TEMPLATE.format(
        name=scraped.get("name", ""),
        brand=scraped.get("brand", ""),
        price=scraped.get("price", ""),
        description=(scraped.get("description", "") or "")[:300],
    )

    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=256,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    # Strip markdown code fences if present
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)

    try:
        meta = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: derive slug from name
        name = scraped.get("name", "product")
        slug = re.sub(r"[^\w\s-]", "", name.lower())
        slug = re.sub(r"[\s_]+", "-", slug)[:60].strip("-")
        meta = {
            "slug": slug or "product",
            "name_ko": scraped.get("name", ""),
            "name_en": "",
            "category": "기타",
        }

    # Ensure slug is safe
    slug = meta.get("slug", "product")
    slug = re.sub(r"[^\w-]", "-", slug.lower())
    slug = re.sub(r"-+", "-", slug).strip("-")
    meta["slug"] = slug or "product"

    return meta


BENEFITS_SYSTEM = """You write for hachizip, a Korean home-interior Instagram creator's product page.
Given a product and the creator's own reel caption, write exactly 3 short benefit bullets in Korean.

Rules:
- Each bullet is one line, 15-32 Korean characters, no emoji, no period at the end.
- Say what the product does for the person living with it, concretely. Prefer what the creator
  actually said in the caption; fall back to facts in the product data.
- Never invent specs, sizes, materials, discounts or claims that are not in the input.
- Plain noun-ending or '-요' free style like '혼자서도 1시간 안에 조립되는 가벼운 모듈'.

Return ONLY a JSON array of 3 strings."""


def write_benefits(product: dict, caption: str = "", scraped: dict = None) -> list:
    """제품 장점 3줄. 릴스 캡션과 제품 정보를 근거로 작성."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY가 설정되지 않았습니다. .env 파일을 확인하세요.")

    scraped = scraped or {}
    prompt = (
        f"brand: {product.get('brand', '')}\n"
        f"name: {product.get('name_ko', '')}\n"
        f"category: {product.get('category', '')}\n"
        f"product page description: {(scraped.get('description', '') or '')[:600]}\n\n"
        f"creator's reel caption:\n{caption[:1500] or '(없음)'}"
    )

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=1500,
        system=BENEFITS_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = "".join(b.text for b in response.content if b.type == "text").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        bullets = [str(b).strip() for b in json.loads(raw) if str(b).strip()]
    except json.JSONDecodeError:
        bullets = [l.strip("-•· \t") for l in raw.splitlines() if l.strip("-•· \t")]
    return bullets[:3]
