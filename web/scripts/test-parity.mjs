// P2.8 — TypeScript side of the shared URL-validation contract corpus.
// Runs tests/fixtures/url_cases.json against web/src/services/validate.ts.
// The Python side is tests/test_url_parity.py (same file, same cases).
// Run: node web/scripts/test-parity.mjs

import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const webRoot = resolve(here, "..");
const fixture = JSON.parse(readFileSync(
  resolve(webRoot, "..", "tests", "fixtures", "url_cases.json"), "utf-8"));

// TypeScript 7 ships no in-process transpile API — compile via the CLI.
const outDir = join(here, ".tmp-parity");
mkdirSync(outDir, { recursive: true });
const tsc = join(webRoot, "node_modules", ".bin",
                 process.platform === "win32" ? "tsc.cmd" : "tsc");
const compiled = spawnSync(tsc, [
  join(webRoot, "src", "services", "validate.ts"),
  "--ignoreConfig", "--module", "esnext", "--target", "es2022",
  "--moduleResolution", "bundler", "--outDir", outDir,
], { cwd: webRoot, stdio: "inherit", shell: true });
if (compiled.status !== 0) {
  console.error("test-parity: tsc compile failed");
  process.exit(1);
}

const { classifyUrl, detectPlatform } =
  await import(pathToFileURL(join(outDir, "services", "validate.js")).href);
rmSync(outDir, { recursive: true, force: true });

let passed = 0, failed = 0;
for (const c of fixture.cases) {
  const got = classifyUrl(c.url, c.forced ?? null);
  let ok = got.valid === c.valid;
  if (ok && "platform" in c) ok = detectPlatform(c.url) === c.platform;
  if (ok) passed += 1;
  else {
    failed += 1;
    console.error("FAIL:", c.url, "forced=" + (c.forced ?? "-"),
      "expected valid=" + c.valid + " platform=" + ("platform" in c ? c.platform : "(any)"),
      "got valid=" + got.valid + " platform=" + got.platform);
  }
}
console.log(`test-parity: ${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
