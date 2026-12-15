// og_image.js — print the main product image URL of any store page (og:image), following redirects.
//   node og_image.js URL   ->  {"url": final_url, "image": image_url, "title": page_title}
const { chromium } = require('playwright-extra');
chromium.use(require('puppeteer-extra-plugin-stealth')());

(async () => {
  const url = process.argv[2];
  if (!url) { process.stderr.write('URL이 필요합니다\n'); process.exit(1); }
  const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--lang=ko-KR', '--disable-blink-features=AutomationControlled', '--no-sandbox'] });
  const context = await browser.newContext({
    userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    locale: 'ko-KR', viewport: { width: 1366, height: 900 },
  });
  const page = await context.newPage();
  try {
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    await page.waitForTimeout(2500);
    const out = await page.evaluate(() => {
      const meta = n => (document.querySelector(`meta[property="${n}"]`) || document.querySelector(`meta[name="${n}"]`) || {}).content || '';
      return { url: location.href, image: meta('og:image') || meta('twitter:image'), title: meta('og:title') || document.title };
    });
    process.stdout.write(JSON.stringify(out));
  } catch (e) {
    process.stderr.write(e.message + '\n');
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
})();
