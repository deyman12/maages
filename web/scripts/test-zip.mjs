// P1.6 — deterministic tests for the relay-mode ZIP builder (no browser).
// Transpiles web/src/features/downloads/zip.ts to ESM, imports it and asserts structured
// success/partial/cancelled behavior. Run: node web/scripts/test-zip.mjs

import { spawnSync } from "node:child_process";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

import JSZip from "jszip";

const here = dirname(fileURLToPath(import.meta.url));
const webRoot = resolve(here, "..");

// TypeScript 7 ships no in-process transpile API — compile via the CLI.
const outDir = join(here, ".tmp-zip");
mkdirSync(outDir, { recursive: true });
const outFile = join(outDir, "features", "downloads", "zip.js");
const tsc = join(webRoot, "node_modules", ".bin",
                 process.platform === "win32" ? "tsc.cmd" : "tsc");
const compiled = spawnSync(tsc, [
  join(webRoot, "src", "features", "downloads", "zip.ts"),
  join(webRoot, "src", "lib", "errors.ts"),
  "--ignoreConfig", "--module", "esnext", "--target", "es2022",
  "--moduleResolution", "bundler", "--outDir", outDir,
], { cwd: webRoot, stdio: "inherit", shell: true });
if (compiled.status !== 0) {
  console.error("test-zip: tsc compile failed");
  process.exit(1);
}

// Node ESM needs explicit extensions; tsc keeps the source specifiers.
const js = readFileSync(outFile, "utf-8");
writeFileSync(outFile, js.replace(/from "(\.[^"]+)"/g,
  (m, spec) => `from "${spec.endsWith(".js") ? spec : spec + ".js"}"`));

let passed = 0, failedChecks = 0;
function check(name, cond) {
  if (cond) { passed += 1; }
  else { failedChecks += 1; console.error("FAIL:", name); }
}

const { buildZip, uniqueName } = await import(pathToFileURL(outFile).href);
rmSync(outDir, { recursive: true, force: true });

function post(nImages, opts = {}) {
  return {
    platform: "pinterest", author: "author", postId: opts.postId || "p1",
    sourceUrl: "https://pin.it/x", caption: null, likes: null,
    comments: null, shares: null, error: opts.error,
    images: Array.from({ length: nImages }, (_, i) => ({
      id: opts.imageId || i.toString(16).padStart(32, "0"),
      index: i + 1, uri: "https://cdn.invalid/" + i,
    })),
  };
}

const okBlob = (data = "x".repeat(2000), type = "image/jpeg") =>
  new Blob([data], { type });
const neverFetch = async (uri) => okBlob();
const failingFetch = (uri) => Promise.reject(new Error("404 for " + uri));

// 1. all success
{
  const res = await buildZip([post(3)], neverFetch);
  check("all-success: ok count", res.ok === 3 && res.failed === 0);
  check("all-success: no failures", res.failures.length === 0);
  const zip = await JSZip.loadAsync(res.blob);
  const names = Object.keys(zip.files).filter((n) => !zip.files[n].dir).sort();
  check("all-success: metadata + 3 images", names.length === 4 &&
        names.some((n) => n.endsWith("_metadata.json")));
}

// 2. partial failure
{
  let n = 0;
  const res = await buildZip([post(3)], async (uri) => {
    n += 1;
    if (n === 2) throw new Error("boom");
    return okBlob("y".repeat(2000) + n);
  });
  check("partial: ok=2 failed=1", res.ok === 2 && res.failed === 1);
  check("partial: reason captured", res.failures.length === 1 &&
        res.failures[0].reason === "boom");
  check("partial: not silent", res.cancelled === false);
}

// 3. all failure
{
  const res = await buildZip([post(2)], failingFetch);
  check("all-failure: ok=0 failed=2", res.ok === 0 && res.failed === 2);
}

// 4. duplicate entry names never overwrite
{
  const res = await buildZip([post(2, { imageId: "a".repeat(32) })],
                             async () => okBlob());
  const zip = await JSZip.loadAsync(res.blob);
  const images = Object.keys(zip.files)
    .filter((n) => n.endsWith(".jpg") && !zip.files[n].dir);
  check("dupes: two distinct entries", images.length === 2);
  // same id AND same index => identical base name
  const dupePost = post(1);
  dupePost.images = [
    { id: "b".repeat(32), index: 1, uri: "u1" },
    { id: "b".repeat(32), index: 1, uri: "u2" },
  ];
  const res2 = await buildZip([dupePost], async () => okBlob());
  const zip2 = await JSZip.loadAsync(res2.blob);
  const names2 = Object.keys(zip2.files).filter((n) => !zip2.files[n].dir);
  check("dupes: .dup1 rename", names2.some((n) => n.includes(".dup1.")));
  const manual = new Set();
  check("uniqueName direct", uniqueName(manual, "f", "x.jpg") === "x.jpg" &&
        uniqueName(manual, "f", "x.jpg") === "x.dup1.jpg");
}

// 5. cancellation is explicit and terminal
{
  let started = 0;
  const res = await buildZip([post(3)], async () => {
    started += 1;
    if (started >= 2) return okBlob();  // jobs 2/3 still resolve fine
    return okBlob();
  }, undefined, () => started < 2);
  check("cancel: flagged", res.cancelled === true);
  check("cancel: skipped counted as failed", res.failed >= 1);
  check("cancel: failures carry reason",
        res.failures.every((f) => f.reason === "cancelled"));
}

// 6. errored/empty posts skipped, progress terminates
{
  const events = [];
  const res = await buildZip(
    [post(0), post(2, { error: "parse failed" }), post(2)],
    async () => okBlob(),
    (done, total) => events.push([done, total]));
  check("skip bad posts", res.ok === 2);
  check("progress terminal", events.length === 2 &&
        events[events.length - 1][0] === 2 &&
        events[events.length - 1][1] === 2);
}

console.log(`test-zip: ${passed} passed, ${failedChecks} failed`);
process.exit(failedChecks ? 1 : 0);
