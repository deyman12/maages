// Real-browser e2e: opens the served UI, fetches a Threads + Instagram +
// Facebook batch, and captures desktop/mobile and light/dark screenshots.
// Usage: node web/scripts/e2e.mjs [baseUrl]   (needs `python main.py --server`)
import { chromium } from "playwright";
import { mkdirSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

const BASE = process.argv[2] || "http://127.0.0.1:8765";
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "reports", "shots");
mkdirSync(OUT, { recursive: true });

const URLS = [
  "https://www.threads.com/share/IacmJJkA6",
  "https://www.instagram.com/p/DfLvOH7FD12/",
  "https://web.facebook.com/share/p/1J4E7insiY/",
  "https://www.threads.com/adbadbasdsa", // must be rejected client-side
].join("\n");

const shots = [];
async function snap(page, name) {
  const path = join(OUT, name + ".png");
  await page.screenshot({ path, fullPage: true });
  shots.push(path);
  console.log("shot:", name);
}

const browser = await chromium.launch();
try {
  for (const [label, viewport] of [
    ["desktop", { width: 1280, height: 900 }],
    ["mobile", { width: 390, height: 844 }],
  ]) {
    const ctx = await browser.newContext({
      viewport, deviceScaleFactor: label === "mobile" ? 2 : 1,
      isMobile: label === "mobile",
    });
    const page = await ctx.newPage();
    await page.goto(BASE, { waitUntil: "networkidle" });
    await snap(page, `${label}-home`);

    await page.locator("textarea").fill(URLS);
    await page.waitForTimeout(300);
    await snap(page, `${label}-validity`);
    await page.getByRole("button", { name: /Fetch/i }).click();
    // wait for the last post card to render its images (live network)
    await page.waitForSelector("img[alt='image 1']", { timeout: 60000 });
    // force lazy tiles to load by scrolling, then wait for completion
    await page.evaluate(async () => {
      for (let y = 0; y <= document.body.scrollHeight; y += 400) {
        window.scrollTo(0, y);
        await new Promise((r) => setTimeout(r, 60));
      }
      window.scrollTo(0, 0);
      await Promise.all([...document.querySelectorAll("img")]
        .map((i) => (i.complete ? null :
          new Promise((r) => { i.onload = i.onerror = r; }))));
    });
    await snap(page, `${label}-results`);

    if (label === "desktop") {
      const [download] = await Promise.all([
        page.waitForEvent("download", { timeout: 180000 }),
        page.getByRole("button", { name: /ZIP \(/ }).click(),
      ]);
      const file = join(OUT, "batch.zip");
      await download.saveAs(file);
      console.log("zip saved:", download.suggestedFilename());
    }

    await page.getByRole("button", { name: /Toggle theme/i }).click();
    await snap(page, `${label}-dark`);
    await ctx.close();
  }
} catch (err) {
  console.error("E2E FAILED:", err.message);
  process.exitCode = 1;
} finally {
  await browser.close();
  console.log("saved:", shots.length, "screenshots in", OUT);
}
