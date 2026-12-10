// Screenshots HTML files with Playwright (chromium, device scale factor 2).
// Usage: node tools/screenshot_html.js <width> <height> <in.html> <out.png> [<in.html> <out.png> ...]
// Playwright is looked up through PLAYWRIGHT_PATH, NODE_PATH, then the usual global places.
const fs = require("fs");
function load() {
  const tries = [process.env.PLAYWRIGHT_PATH, "playwright", "/opt/node-tools/node_modules/playwright",
    "/opt/node22/lib/node_modules/playwright"].filter(Boolean);
  for (const t of tries) { try { return require(t); } catch (e) { /* next */ } }
  console.error("playwright for node not found (set PLAYWRIGHT_PATH)"); process.exit(2);
}
(async () => {
  const { chromium } = load();
  const [w, h, ...files] = process.argv.slice(2);
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: +w, height: +h }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  for (let i = 0; i + 1 < files.length; i += 2) {
    await page.goto("file://" + require("path").resolve(files[i]));
    await page.screenshot({ path: files[i + 1] });
  }
  await browser.close();
})();
