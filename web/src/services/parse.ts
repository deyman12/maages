// Platform detection + pure HTML/JSON extraction — mirrors the Python core
// in src/meta_images/core/. All parse*() functions are pure (text -> data),
// so they run offline against saved fixtures (scripts/validate.mjs).
//
// Scraped page JSON is treated as unknown and read through the small
// guarded accessors below (P2.7); nothing trusts a field's type.

import type { ImageRef, Platform } from "../types/types";

type JsonObj = Record<string, unknown>;

const isJsonObj = (v: unknown): v is JsonObj =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const asArr = (v: unknown): unknown[] | null =>
  Array.isArray(v) ? v : null;
const asStr = (v: unknown): string | null =>
  typeof v === "string" ? v : null;
const asNum = (v: unknown): number | null =>
  typeof v === "number" ? v : null;

// Property-path reader: get(node, "image_versions2", "candidates", 0, "url")
function get(v: unknown, ...path: (string | number)[]): unknown {
  let cur: unknown = v;
  for (const k of path) {
    if (Array.isArray(cur) && typeof k === "number") cur = cur[k];
    else if (isJsonObj(cur)) cur = cur[k];
    else return undefined;
  }
  return cur;
}

export function deescape(text: string): string {
  return text.replaceAll("\\/", "/").replaceAll('\\"', '"');
}

function metaContent(html: string, property: string): string | null {
  const m = html.match(new RegExp(
    `<meta[^>]+property="${property}"[^>]+content="([^"]*)"`, "i"));
  if (!m) return null;
  return m[1]
    .replace(/&amp;/g, "&").replace(/&quot;/g, '"')
    .replace(/&#x([0-9a-f]+);?/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);?/g, (_, d) => String.fromCodePoint(Number(d)));
}

function num(text: string, re: RegExp): number | null {
  const m = text.match(re);
  return m ? Number(m[1]) : null;
}

// Balanced-bracket JSON array extraction starting at/after `key`.
export function extractJsonArray(text: string, key: string, fromIndex = 0): unknown[] | null {
  const idx = text.indexOf(key, fromIndex);
  if (idx < 0) return null;
  const start = text[idx + key.length - 1] === "["
    ? idx + key.length - 1 : text.indexOf("[", idx);
  if (start < 0) return null;
  let depth = 0, i = start, inStr = false, esc = false;
  for (; i < text.length; i++) {
    const c = text[i];
    if (inStr) {
      if (esc) esc = false;
      else if (c === "\\") esc = true;
      else if (c === '"') inStr = false;
    } else if (c === '"') inStr = true;
    else if (c === "[") depth++;
    else if (c === "]") { depth--; if (!depth) break; }
  }
  try {
    const parsed: unknown = JSON.parse(text.slice(start, i + 1));
    return Array.isArray(parsed) ? parsed : null;
  } catch { return null; }
}

interface Candidate { width: number; height: number; url: string; }

function pickBest(candidates: unknown): Candidate | null {
  let best: Candidate | null = null;
  for (const raw of asArr(candidates) || []) {
    const url = asStr(get(raw, "url"));
    const width = asNum(get(raw, "width"));
    if (!url || !width) continue;
    const cand: Candidate = { width, height: asNum(get(raw, "height")) ?? 0, url };
    if (!best || cand.width * cand.height > best.width * best.height) best = cand;
  }
  return best;
}

// ---------- Facebook ----------

const FB_IMAGE_RE = /"(?:viewer_)?image":\{"height":(\d+),"width":(\d+),"uri":"(https:\/\/scontent[^"]+)"\},"id":"(\d+)"/g;
// og:description is truncated by Facebook itself; the full story text is
// embedded at story.message.text.
const FB_STORY_TEXT_RE = /"story":\{"message":\{"text":"((?:[^"\\]|\\.)*)"/;

export function parseFacebookImages(pageText: string): ImageRef[] {
  const text = deescape(pageText);
  const images: ImageRef[] = [];
  const seen = new Set<string>();
  for (const m of text.matchAll(FB_IMAGE_RE)) {
    if (seen.has(m[4])) continue;
    seen.add(m[4]);
    images.push({ id: m[4], index: images.length + 1,
      width: Number(m[2]), height: Number(m[1]), uri: m[3] });
  }
  return images;
}

export function parseFacebookMeta(postUrl: string, pageText: string) {
  const text = deescape(pageText);
  const storyFbid = text.match(/"story_fbid":\[?"(\d{12,20})/)?.[1] || null;
  const slug = postUrl.match(/facebook\.com\/([A-Za-z0-9._-]{3,})\/posts/)?.[1]
    || text.match(/"comet_permalink_url":"https:\/\/web\.facebook\.com\/([^/"]+)\/posts/)?.[1];
  const title = metaContent(pageText, "og:title") || "";
  let caption = metaContent(pageText, "og:description");
  const full = text.match(FB_STORY_TEXT_RE);
  if (full) {
    try {
      const parsed: unknown = JSON.parse(`"${full[1]}"`);
      if (parsed) caption = String(parsed);
    } catch { /* keep og fallback */ }
  }
  return {
    platform: "facebook" as Platform,
    storyFbid,
    author: slug || title.replace(/ on Facebook.*$/, "").replace(/'s post.*$/, "") || "unknown",
    caption,
    avatarUrl: text.match(/"actor_photo"[\s\S]{0,400}?"uri":"(https:\/\/scontent[^"]+)"/)?.[1] || null,
    // Anonymous Facebook pages do not expose like/comment/share counters.
    likes: null, comments: null, shares: null,
  };
}

export function facebookSetUrl(storyFbid: string): string {
  return `https://www.facebook.com/media/set/?set=pcb.${storyFbid}`;
}

// ---------- Threads ----------

export function parseThreadsPost(pageText: string) {
  const text = deescape(pageText);
  const code = metaContent(pageText, "og:url")?.match(/\/post\/([A-Za-z0-9]+)/)?.[1]
    || text.match(/"thread_id":"gid:\/\/ig:([A-Za-z0-9]+)/)?.[1];
  const out = { platform: "threads" as Platform, author: "unknown",
    postId: code || "unknown", caption: null as string | null,
    likes: null as number | null, quotes: null as number | null,
    avatarUrl: null as string | null, images: [] as ImageRef[] };

  const anchor = code ? text.indexOf(`"code":"${code}"`) : -1;
  if (anchor < 0) return out;
  // carousel_media can sit ~40k chars before the code anchor
  const win = text.slice(Math.max(0, anchor - 120000), anchor + 60000);

  out.author = win.match(/"username":"([^"]+)"/)?.[1] || out.author;
  out.likes = num(win, /"like_count":(\d+)/);
  out.quotes = num(win, /"quote_count":(\d+)/);
  out.avatarUrl = win.match(/"profile_pic_url":"([^"]+)"/)?.[1] || null;
  const cap = win.match(/"caption":\{"text":"((?:[^"\\]|\\.)*)"/);
  if (cap) {
    try { out.caption = JSON.parse(`"${cap[1]}"`); } catch { out.caption = cap[1]; }
  }

  const carousel = extractJsonArray(win, '"carousel_media":[');
  const items: unknown[] = carousel || [];
  if (!carousel) {
    const ivIdx = win.indexOf('"image_versions2"');
    if (ivIdx >= 0) {
      const cands = extractJsonArray(win, '"candidates":[', ivIdx);
      if (cands) items.push({ candidates: cands });
    }
  }
  out.images = items.map((item, i) => {
    const cands = get(item, "image_versions2", "candidates") || get(item, "candidates");
    const best = pickBest(cands);
    if (!best) return null;
    const id = String(get(item, "pk") || get(item, "code") ||
      best.url.match(/\/v\/([^/?]+)/)?.[1]?.replace(/[^\w.-]+/g, "_") ||
      `image${i + 1}`);
    return { id, index: i + 1, width: best.width, height: best.height, uri: best.url };
  }).filter(Boolean) as ImageRef[];
  return out;
}

// ---------- Instagram ----------
// Non-age-restricted /p/<code>/ pages embed the full media object in a
// <script type="application/json"> block. Raw text is used here —
// deescaping would corrupt the JSON blocks.

const IG_SCRIPT_RE = /<script[^>]+type="application\/json"[^>]*>([\s\S]*?)<\/script>/g;

function findInstagramMedia(root: unknown): JsonObj | null {
  const stack: unknown[] = [root];
  while (stack.length) {
    const node = stack.pop();
    if (Array.isArray(node)) { stack.push(...node); continue; }
    const o = isJsonObj(node) ? node : null;
    if (o) {
      if (("carousel_media" in o || "image_versions2" in o)
        && (String(o.__typename || "").endsWith("Media") || "code" in o)) {
        return o;
      }
      stack.push(...Object.values(o));
    }
  }
  return null;
}

export function parseInstagramPost(pageText: string, postUrl = "") {
  const code = postUrl.match(/instagram\.com\/(?:p|reel|reels)\/([A-Za-z0-9_-]+)/)?.[1] || "unknown";
  const out = { platform: "instagram" as Platform, author: "unknown", postId: code,
    caption: null as string | null, likes: null as number | null,
    comments: null as number | null, shares: null as number | null,
    avatarUrl: null as string | null, images: [] as ImageRef[],
    warning: null as string | null };

  let media: JsonObj | null = null;
  for (const m of pageText.matchAll(IG_SCRIPT_RE)) {
    if (!m[1].includes("image_versions2")) continue;
    try { media = findInstagramMedia(JSON.parse(m[1])); } catch { continue; }
    if (media) break;
  }

  if (media) {
    const m = media; // const for closure narrowing
    out.author = asStr(get(m, "user", "username")) || asStr(m.username) || out.author;
    out.postId = asStr(m.code) || out.postId;
    out.caption = asStr(get(m, "caption", "text")) || null;
    out.likes = asNum(m.like_count);
    out.comments = asNum(m.comment_count);
    out.avatarUrl = asStr(get(m, "user", "profile_pic_url"))
      || asStr(m.profile_picture_url) || null;
    const items: unknown[] = asArr(m.carousel_media) || [m];
    out.images = items.map((raw, i) => {
      const url = asStr(get(raw, "image_versions2", "candidates", 0, "url"));
      if (!url) return null;
      const id = String(get(raw, "pk") || get(raw, "code") || m.code || `image${i + 1}`);
      return { id, index: i + 1, width: asNum(get(raw, "original_width")) ?? 0,
        height: asNum(get(raw, "original_height")) ?? 0, uri: url };
    }).filter(Boolean) as ImageRef[];
  }
  if (!out.images.length) {
    const og = metaContent(pageText, "og:image");
    if (og) {
      out.images = [{ id: code, index: 1, width: null, height: null, uri: og }];
      out.warning = "Full carousel not embedded — this post is age-restricted, so only the first image is public.";
    } else {
      out.warning = "No public image data found for this post.";
    }
  }
  if (out.author === "unknown") {
    out.author = (metaContent(pageText, "og:title") || "")
      .replace(/ on Instagram.*$/, "") || "unknown";
  }
  return out;
}

// ---------- Pinterest ----------
// Public /pin/<id>/ pages server-render the whole pin inside a Relay script.
// Raw text only — the payload is plain JSON. Originals live at
// i.pinimg.com/originals/<h1>/<h2>/<h3>/<sig>.jpg (exactly three 2-hex
// segments or S3 denies).

const PINTEREST_RELAY_RE =
  /<script data-relay-completed-request="true"[^>]*>([\s\S]*?)<\/script>/g;
const PIN_ID_RE = /pinterest\.[a-z.]+\/pin\/(?:[^/?#]+\/)?(\d+)/i;

function findPinterestPin(node: unknown, depth = 0): JsonObj | null {
  if (depth > 12) return null;
  if (Array.isArray(node)) {
    for (const v of node) { const f = findPinterestPin(v, depth + 1); if (f) return f; }
    return null;
  }
  const o = isJsonObj(node) ? node : null;
  if (o) {
    if (o.__typename === "Pin"
      && ("images_orig" in o || "carouselData" in o)) return o;
    for (const v of Object.values(o)) {
      const f = findPinterestPin(v, depth + 1);
      if (f) return f;
    }
  }
  return null;
}

function pinterestPinFromHtml(pageText: string): JsonObj | null {
  for (const m of pageText.matchAll(PINTEREST_RELAY_RE)) {
    const payload = m[1].trim().match(/\("([^"]*)",\s*(\{[\s\S]*\})\);?\s*$/);
    if (!payload) continue;
    let data: unknown;
    try { data = JSON.parse(payload[2]); } catch { continue; }
    const pin = findPinterestPin(data);
    if (pin) return pin;
  }
  return null;
}

export function parsePinterestPin(pageText: string, postUrl = "", canonical = "") {
  const urlId = canonical.match(PIN_ID_RE)?.[1] || postUrl.match(PIN_ID_RE)?.[1];
  const out = { platform: "pinterest" as Platform, author: "pinterest",
    postId: urlId || "unknown", caption: null as string | null,
    likes: null as number | null, comments: null as number | null,
    shares: null as number | null, avatarUrl: null as string | null,
    images: [] as ImageRef[], warning: null as string | null };

  const pin = pinterestPinFromHtml(pageText);
  if (pin) {
    out.postId = urlId || out.postId;
    const boardSegs = String(get(pin, "board", "url") || "").split("/").filter(Boolean);
    if (boardSegs.length) out.author = boardSegs[0];
    out.caption = asStr(pin.description) || asStr(pin.title) || null;
    out.shares = asNum(pin.repinCount);
    const sigs: string[] = [];
    const push = (s: string | null | undefined) => { if (s && !sigs.includes(s)) sigs.push(s); };
    for (const slot of asArr(get(pin, "carouselData", "carouselSlots")) || [])
      push(asStr(get(slot, "imageSignature")));
    push(asStr(pin.imageSignature));
    out.images = sigs.map((sig, i) => ({
      id: sig, index: i + 1, width: null, height: null,
      uri: `https://i.pinimg.com/originals/${sig.slice(0, 2)}/${sig.slice(2, 4)}/${sig.slice(4, 6)}/${sig}.jpg`,
    }));
    const origUrl = asStr(get(pin, "images_orig", "url"));
    if (!out.images.length && origUrl) {
      out.images = [{ id: String(pin.imageSignature || "image"), index: 1,
        width: null, height: null, uri: origUrl }];
    }
    if (get(pin, "isVideo")) out.warning = "Video pin — only the cover image is available.";
  }
  if (!out.images.length) {
    const og = metaContent(pageText, "og:image");
    if (og) {
      out.images = [{ id: out.postId, index: 1, width: null, height: null, uri: og }];
      if (!pin) out.warning = "No embedded pin data found — only the preview image is public.";
    } else {
      out.warning = "No public image data found for this pin.";
    }
  }
  return out;
}
