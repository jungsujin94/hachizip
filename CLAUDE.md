# productspage

## 개요
인스타그램(@hachizip) 릴스에 나온 제품을 오늘의집 큐레이터 링크로 연결하는
GitHub Pages 페이지("릴스에 나온 그 제품")를 자동으로 빌드합니다.
릴스(또는 사진 게시물)가 연결된 제품만 페이지에 나옵니다. 쿠팡은 쓰지 않습니다.

## 핵심 파일
- `pipeline.py` — 메인 진입점 (`--reel`, `--publish`)
- `reel.py` — 인스타그램 게시물 연결: 커버 저장, 장점 3줄, 기존 제품에 릴스 붙이기
- `scraper.js` — Playwright 스크래퍼 (ohou.se)
- `renderer.py` — 수채화 스케치 + 배경 제거 엔진
- `extractor.py` — Claude API: slug·제품명·카테고리 추출, 장점 3줄 작성
- `page.py` — index.html 생성기 (디자인 CSS 포함)

## API 키
`.env` 파일에 `ANTHROPIC_API_KEY` 필요 (`.env.example` 참고). 절대 커밋 금지.

## 실행
```bash
# 새 제품 + 릴스
python pipeline.py 오늘의집_큐레이터_링크 --reel 인스타그램_URL

# 기존 제품에 릴스만 연결
python reel.py SLUG 인스타그램_URL

# 페이지만 다시 생성
python page.py
```

## 출력
- `products/{slug}.png` — 수채화 스케치 이미지 (투명 배경)
- `covers/{slug}.jpg` — 인스타그램 게시물 커버
- `products.json` — 누적 제품 데이터 (gitignore 됨). 릴스 관련 필드: `reel_url`, `cover`, `benefits`, `reel_date`
- `index.html` — GitHub Pages 배포용 페이지

## 디자인
인스타그램과 같은 흰 바탕·시스템 글꼴·구분선(#DBDBDB). 브랜드 색은 릴스 커버에서 뽑은 캐러멜 브라운(#B0703C, 하치 털·원목 가구). 오늘의집 버튼은 브랜드 블루(#469DF5) + 로고.
글자는 최소한으로 유지합니다 (헤드라인 한 줄, 장점 3줄).

## 스킬 호출
Claude Code에서 `/productspage [URL]` 입력

## 설치 (최초 1회)
```bash
pip install -r requirements.txt
npm install
npx playwright install chromium
```
