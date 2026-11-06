// Offline parser validation against saved HTML fixtures.
// Usage: node --experimental-strip-types web/scripts/validate.mjs <fixture-dir>
// Expected files in <fixture-dir>: fb_post.html, fb_set.html, threads.html, ig_post.html, pinterest.html
import { readFileSync, existsSync } from "fs";
import { join } from "path";
import {
  parseFacebookImages, parseFacebookMeta, parseThreadsPost, parseInstagramPost,
  parsePinterestPin,
} from "../src/services/parse.ts";

const dir = process.argv[2];
if (!dir || !existsSync(dir)) {
  console.error("usage: node validate.mjs <fixture-dir> (needs fb_post.html, fb_set.html, threads.html, ig_post.html)");
  process.exit(2);
}
const read = (f) => readFileSync(join(dir, f), "utf-8");

const fb = parseFacebookMeta("https://web.facebook.com/x/posts/pfbidABC", read("fb_post.html"));
console.log("FB meta:", fb.author, "| story:", fb.storyFbid, "| caption:", (fb.caption || "").slice(0, 40));
const fbImgs = parseFacebookImages(read("fb_set.html"));
console.log("FB set images:", fbImgs.length, fbImgs.map((i) => `${i.width}x${i.height}`).join(" "));

const th = parseThreadsPost(read("threads.html"));
console.log("Threads:", th.author, "| likes:", th.likes, "| images:", th.images.length,
  th.images.map((i) => `${i.width}x${i.height}`).join(" "));

const ig = parseInstagramPost(read("ig_post.html"),
  "https://www.instagram.com/p/DfLvOH7FD12/?utm_source=ig_web_copy_link");
console.log("IG:", ig.author, "| likes:", ig.likes, "| comments:", ig.comments,
  "| images:", ig.images.length, ig.images.map((i) => `${i.width}x${i.height}`).join(" "));

const pi = parsePinterestPin(read("pinterest.html"),
  "https://id.pinterest.com/pin/807551776975961652/",
  "https://www.pinterest.com/pin/807551776975961652/");
console.log("Pinterest:", pi.author, "| shares:", pi.shares, "| images:", pi.images.length,
  pi.images.map((i) => i.uri.match(/originals\/(.+)\//)?.[1] || "?").join(" "));

const pass = fbImgs.length === 8 && th.images.length === 4 && ig.images.length === 3
  && pi.images.length === 5 && pi.author === "trulyaccursed";
console.log(pass ? "OK — all parsers extracted images" : "FAIL — a parser found nothing");
process.exit(pass ? 0 : 1);
