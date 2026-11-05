// Real-browser e2e: opens the served UI, fetches a Threads + Instagram +
// Facebook batch, and captures desktop/mobile screenshots. Asserts ZIP
// downloads are non-empty and correctly named.
// Usage: node web/scripts/e2e.mjs [baseUrl]   (needs `python main.py --server`)
import { chromium } from "playwright";
import { mkdirSync, statSync, rmSync } from "fs";
import { join, dirname } from "path";
import { fileURLToPath } from "url";

const BASE = process.argv[2] || "http://127.0.0.1:8765";
const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "reports", "shots");
mkdirSync(OUT, { recursive: true });

const URLS = [
  "https://www.threads.com/share/IacmJJkA6",
  "https://www.instagram.com/p/DfLvOH7FD12/",
  "https://web.facebook.com/share/p/1J4E7insiY/",
  "https://www.threads.com/share/HG-Q_AiVM", // hyphen+underscore share id must validate
  "https://www.threads.com/adbadbasdsa", // must be rejected client-side
].join("\n");

const failures = [];
function check(name, cond, detail = "") {
  console.log((cond ? "PASS " : "FAIL ") + name + (detail ? " — " + detail : ""));
  if (!cond) failures.push(name);
}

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
    ["a55", { width: 360, height: 800 }], // Samsung Galaxy A55
  ]) {
    const ctx = await browser.newContext({
      viewport, deviceScaleFactor: label === "desktop" ? 1 : 2,
      acceptDownloads: true,
    });
    const page = await ctx.newPage();
    await page.goto(BASE, { waitUntil: "networkidle" });
    await snap(page, `${label}-home`);

    // controls live in the card, header is gone
    check(`${label}: Maages branding in card`, await page.locator("h1", { hasText: "Maages" }).count() === 1);
    check(`${label}: status dot present`, await page.locator('[role="status"]').count() === 1);

    await page.locator("textarea").fill(URLS);
    await page.waitForTimeout(300);
    await snap(page, `${label}-validity`);
    const validity = await page.locator("body").innerText();
    check(`${label}: junk URL rejected`, validity.includes("adbadbasdsa"));
    check(`${label}: hyphen share URL accepted`, !validity.includes("Invalid threads post URL (expected") ||
      !validity.includes("HG-Q_AiVM — Invalid"));

    await page.getByRole("button", { name: /^Fetch$/i }).click();
    // capture the progress section mid-run (before the last URL completes)
    await page.waitForTimeout(2500);
    if (label === "desktop") {
      const bar = page.locator(".progress-inflight");
      check("desktop: in-flight segment animating mid-run", await bar.count() > 0);
      await page.locator("section.neu").first()
        .screenshot({ path: join(OUT, "desktop-progress-midrun.png") });
    }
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

    await page.waitForFunction(
      () => /Finished \d+ URLs?/.test(document.body.innerText), { timeout: 120000 });
    const bodyText = await page.locator("body").innerText();
    check(`${label}: progress completed state`, /Finished \d+ URLs?/.test(bodyText));
    check(`${label}: timers frozen after completion`, !/elapsed/i.test(bodyText));

    if (label === "desktop") {
      // batch ZIP: must be non-trivial and named maages_batch_Nposts_Mimages.zip
      const [batch] = await Promise.all([
        page.waitForEvent("download", { timeout: 180000 }),
        page.getByRole("button", { name: /ZIP \(/ }).click(),
      ]);
      const file = join(OUT, "batch.zip");
      rmSync(file, { force: true });
      await batch.saveAs(file);
      const size = statSync(file).size;
      check("batch zip named", /^maages_batch_\d+posts_\d+images\.zip$/.test(batch.suggestedFilename()), batch.suggestedFilename());
      check("batch zip > 100KB", size > 100_000, size + " bytes");

      // per-post ZIP: <author>_<postid>_<count>.zip
      const [one] = await Promise.all([
        page.waitForEvent("download", { timeout: 180000 }),
        page.getByRole("button", { name: "ZIP this post" }).first().click(),
      ]);
      const oneFile = join(OUT, "post.zip");
      rmSync(oneFile, { force: true });
      await one.saveAs(oneFile);
      const oneSize = statSync(oneFile).size;
      check("post zip named author_postid_count", /^[A-Za-z0-9._-]+_[A-Za-z0-9]+_\d+\.zip$/.test(one.suggestedFilename()), one.suggestedFilename());
      check("post zip > 50KB", oneSize > 50_000, oneSize + " bytes");

      // history modal (records written by fetch + zip)
      await page.getByRole("button", { name: /Open URL history/i }).click();
      await page.waitForSelector("text=URL history");
      await snap(page, "desktop-history");
      check("history lists URLs", (await page.locator("li").count()) >= 4);
      await page.getByRole("button", { name: /Close history/i }).click();
    }

    // single-image download filename: <id>_<index>.<ext>
    const dl = page.locator('a[download]').first();
    if (await dl.count()) {
      const href = await dl.getAttribute("href");
      check("image href carries name param", /name=[^&]+/.test(href || ""), href || "");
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
  if (failures.length) {
    console.error("CHECKS FAILED:", failures.join(", "));
    process.exitCode = 1;
  } else {
    console.log("all checks passed");
  }
}
