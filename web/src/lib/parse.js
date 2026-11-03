// Platform detection + pure HTML/JSON extraction. Mirrors the CLI's
// src/fbimages/extract.py. All parse*() functions are pure (text -> data),
// so they can be unit-tested offline against saved fixtures.

export function detectPlatform(url) {
  if (/threads\.com/i.test(url)) return "threads";
  if (/instagram\.com/i.test(url)) return "instagram";
  if (/facebook\.com|fb\.me/i.test(url)) return "facebook";
  return null;
}

export function deescape(text) {
  return text.replaceAll("\\/", "/").replaceAll('\\"', '"');
}

function metaContent(html, property) {
  const m = html.match(new RegExp(
    `<meta[^>]+property="${property}"[^>]+content="([^"]*)"`, "i"));
  if (!m) return null;
  return m[1]
    .replace(/&amp;/g, "&").replace(/&quot;/g, '"')
    .replace(/&#x([0-9a-f]+);?/gi, (_, h) => String.fromCodePoint(parseInt(h, 16)))
    .replace(/&#(\d+);?/g, (_, d) => String.fromCodePoint(Number(d)));
}

function num(text, re) {
  const m = text.match(re);
  return m ? Number(m[1]) : null;
}

function imageId(uri, index) {
  return (uri.match(/\/v\/([^/?]+)/)?.[1] || `image${index}`).replace(/[^\w.-]+/g, "_");
}

// Balanced-bracket JSON array extraction starting at/after `key`.
export function extractJsonArray(text, key, fromIndex = 0) {
  const idx = text.indexOf(key, fromIndex);
  if (idx < 0) return null;
  const start = text.indexOf("[", idx + key.length - 1) >= 0
    ? (text[idx + key.length - 1] === "[" ? idx + key.length - 1 : text.indexOf("[", idx))
    : -1;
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
  try { return JSON.parse(text.slice(start, i + 1)); } catch { return null; }
}

function pickBest(candidates) {
  let best = null;
  for (const c of candidates || []) {
    if (!c.url || !c.width) continue;
    if (!best || c.width * c.height > best.width * best.height) best = c;
  }
  return best;
}

// ---------- Facebook ----------

const FB_IMAGE_RE = /"(?:viewer_)?image":\{"height":(\d+),"width":(\d+),"uri":"(https:\/\/scontent[^"]+)"\},"id":"(\d+)"/g;

export function parseFacebookImages(pageText) {
  const text = deescape(pageText);
  const images = [], seen = new Set();
  for (const m of text.matchAll(FB_IMAGE_RE)) {
    if (seen.has(m[4])) continue;
    seen.add(m[4]);
    images.push({ id: m[4], index: images.length + 1,
      width: Number(m[2]), height: Number(m[1]), uri: m[3] });
  }
  return images;
}

export function parseFacebookMeta(postUrl, pageText) {
  const text = deescape(pageText);
  const storyFbid = text.match(/"story_fbid":\[?"(\d{12,20})/)?.[1] || null;
  const slug = postUrl.match(/facebook\.com\/([A-Za-z0-9._-]{3,})\/posts/)?.[1]
    || text.match(/"comet_permalink_url":"https:\/\/web\.facebook\.com\/([^/"]+)\/posts/)?.[1];
  const title = metaContent(pageText, "og:title") || "";
  return {
    platform: "facebook",
    storyFbid,
    author: slug || title.replace(/ on Facebook.*$/, "").replace(/'s post.*$/, "") || "unknown",
    caption: metaContent(pageText, "og:description"),
    avatarUrl: text.match(/"actor_photo"[\s\S]{0,400}?"uri":"(https:\/\/scontent[^"]+)"/)?.[1] || null,
    // Anonymous Facebook pages do not expose like/comment/share counters.
    likes: null, comments: null, shares: null,
  };
}

export function facebookSetUrl(storyFbid) {
  return `https://www.facebook.com/media/set/?set=pcb.${storyFbid}`;
}

// ---------- Threads ----------

export function parseThreadsPost(pageText) {
  const text = deescape(pageText);
  const code = metaContent(pageText, "og:url")?.match(/\/post\/([A-Za-z0-9]+)/)?.[1]
    || text.match(/"thread_id":"gid:\/\/ig:([A-Za-z0-9]+)/)?.[1];
  const out = { platform: "threads", author: "unknown", caption: null,
    likes: null, quotes: null, avatarUrl: null, images: [] };

  const anchor = code ? text.indexOf(`"code":"${code}"`) : -1;
  if (anchor < 0) return out;
  // carousel_media can sit ~40k chars before the code anchor
  const win = text.slice(Math.max(0, anchor - 120000), anchor + 60000);

  out.author = win.match(/"username":"([^"]+)"/)?.[1] || out.author;
  out.likes = num(win, /"like_count":(\d+)/);
  out.quotes = num(win, /"quote_count":(\d+)/);
  out.avatarUrl = win.match(/"profile_image_url":"([^"]+)"/)?.[1] || null;
  const cap = win.match(/"caption":\{"text":"((?:[^"\\]|\\.)*)"/)?.[1];
  if (cap) {
    try { out.caption = JSON.parse(`"${cap}"`); } catch { out.caption = cap; }
  }

  const carousel = extractJsonArray(win, '"carousel_media":[');
  if (carousel) {
    out.images = carousel.map((item, i) => {
      const best = pickBest(item.image_versions2?.candidates);
      return best ? { id: imageId(best.url, i + 1), index: i + 1,
        width: best.width, height: best.height, uri: best.url } : null;
    }).filter(Boolean);
  } else {
    const ivIdx = win.indexOf('"image_versions2"');
    if (ivIdx >= 0) {
      const cands = extractJsonArray(win, '"candidates":[', ivIdx);
      const best = pickBest(cands);
      if (best) out.images = [{ id: imageId(best.url, 1), index: 1,
        width: best.width, height: best.height, uri: best.url }];
    }
  }
  return out;
}

// ---------- Instagram ----------

export function parseInstagramPost(pageText) {
  const og = metaContent(pageText, "og:image");
  const desc = metaContent(pageText, "og:description") || "";
  const title = metaContent(pageText, "og:title") || "";
  const author = desc.match(/ - ([\w._]+) on /)?.[1]
    || title.match(/^(.+?) on Instagram/)?.[1] || "unknown";
  const images = og ? [{ id: imageId(og, 1), index: 1, width: null, height: null, uri: og }] : [];
  return {
    platform: "instagram", author, caption: null,
    likes: Number(desc.match(/([\d,.]+) likes/)?.[1].replace(/[,.]/g, "")) || null,
    comments: Number(desc.match(/([\d,.]+) comments/)?.[1].replace(/[,.]/g, "")) || null,
    shares: null, avatarUrl: null, images,
    warning: images.length
      ? "Instagram only exposes the first carousel image to anonymous visitors."
      : "No public image data found for this post.",
  };
}
