// Data engine: talks to the local meta-images server when reachable,
// otherwise falls back to a user-configured relay + in-browser parsers.
// No third-party public proxies: browser fetches of Meta pages are blocked
// by CORS, so a relay you control (or `python main.py --server`) is required.

import {
  detectPlatform, parseFacebookImages, parseFacebookMeta,
  parseThreadsPost, parseInstagramPost, facebookSetUrl,
} from "./parse.js";
import { classifyUrl } from "./validate.js";

const SERVER_KEY = "mi.serverBase";
const RELAY_KEY = "mi.relay";

export function getRelay() { return localStorage.getItem(RELAY_KEY) || ""; }
export function setRelay(tpl) {
  if (tpl) localStorage.setItem(RELAY_KEY, tpl);
  else localStorage.removeItem(RELAY_KEY);
}

export async function probeServer(base) {
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1800);
    const r = await fetch((base || "") + "/api/health", { signal: ctrl.signal });
    clearTimeout(timer);
    const j = await r.json();
    return !!(j && j.ok);
  } catch { return false; }
}

// Returns "" for same-origin, an absolute base for a configured server, or null.
export async function findServer() {
  const saved = localStorage.getItem(SERVER_KEY);
  const candidates = [saved, window.location.origin.startsWith("http")
    ? window.location.origin : null, "http://127.0.0.1:8765"]
    .filter((v) => v !== null && v !== undefined && v !== "null");
  for (const c of candidates) {
    if (await probeServer(c)) {
      localStorage.setItem(SERVER_KEY, c);
      return c;
    }
  }
  return null;
}

export function connectServer(base) { localStorage.setItem(SERVER_KEY, base ?? ""); }

function normalizeServerPost(p) {
  return {
    platform: p.platform, author: p.author, postId: p.postId,
    caption: p.caption, avatarUrl: p.avatarUrl, likes: p.likes,
    comments: p.comments, shares: p.shares, warning: p.warning,
    sourceUrl: p.sourceUrl || p.url, canonicalUrl: p.canonicalUrl,
    error: p.error || null,
    images: (p.images || []).map((i) => ({ ...i })),
  };
}

// ---------- relay (local-parser) mode ----------

async function relayTarget(relay, url) {
  return relay.includes("{url}")
    ? relay.replace("{url}", encodeURIComponent(url))
    : relay.replace("{_}", url);
}

async function relayFetch(relay, url) {
  const resp = await fetch(await relayTarget(relay, url));
  if (!resp.ok) throw new Error("Relay returned HTTP " + resp.status);
  return resp.text();
}

async function relayBlob(relay, url) {
  const resp = await fetch(await relayTarget(relay, url));
  if (!resp.ok) throw new Error("Relay returned HTTP " + resp.status);
  return resp.blob();
}

async function localParseOne(url, relay, platform) {
  const plat = platform || detectPlatform(url);
  if (!plat) throw new Error("Unsupported URL: " + url);
  const html = await relayFetch(relay, url);
  if (plat === "facebook") {
    const meta = parseFacebookMeta(url, html);
    if (!meta.storyFbid) throw new Error("story_fbid not found (removed or age-restricted post)");
    const setHtml = await relayFetch(relay, facebookSetUrl(meta.storyFbid));
    const images = parseFacebookImages(setHtml);
    return { ...meta, postId: meta.storyFbid, sourceUrl: url,
      comments: null, shares: null, images };
  }
  if (plat === "threads") {
    const t = parseThreadsPost(html);
    return { ...t, shares: t.quotes, sourceUrl: url, comments: null };
  }
  const clean = url.split("?")[0];
  const igHtml = clean === url ? html : await relayFetch(relay, clean);
  return { ...parseInstagramPost(igHtml, clean), sourceUrl: url };
}

// ---------- public engine API ----------

export function createEngine({ serverBase, relay }) {
  const server = serverBase !== null ? serverBase : undefined;
  const mode = server !== undefined && server !== null ? "server"
    : relay ? "relay" : "none";

  async function parse(urls, source) {
    // Shape-check first so junk never reaches the network; rejected URLs are
    // reported inline (App chip), not as result cards.
    const classified = urls.map((u) => ({ url: u, info: classifyUrl(u, source) }));
    const rejected = classified.filter((c) => !c.info.valid)
      .map((c) => ({ url: c.url, reason: c.info.reason }));
    const accepted = classified.filter((c) => c.info.valid).map((c) => c.url);

    let parsed = [];
    if (accepted.length) {
      if (mode === "server") {
        const resp = await fetch(server + "/api/parse", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ urls: accepted, source: source || null }),
        });
        if (!resp.ok) throw new Error("Server HTTP " + resp.status +
          (resp.status === 403 ? " (blocked?)" : ""));
        const data = await resp.json();
        parsed = data.posts.map(normalizeServerPost);
      } else if (mode === "relay") {
        for (const url of accepted) {
          try { parsed.push(await localParseOne(url, relay, source)); }
          catch (err) {
            parsed.push({ platform: detectPlatform(url) || "unknown",
              author: "unknown", postId: "unknown", images: [],
              sourceUrl: url, error: String(err.message || err) });
          }
        }
      } else {
        throw new Error("No backend available");
      }
    }
    return { posts: parsed, rejected };
  }

  async function zip(urls, source, onProgress) {
    const valid = urls.filter((u) => classifyUrl(u, source).valid);
    if (!valid.length) throw new Error("No valid post URLs to pack.");
    if (mode === "server") {
      onProgress && onProgress({ stage: "Server is fetching and packaging…" });
      const resp = await fetch(server + "/api/zip", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ urls: valid, source: source || null }),
      });
      if (!resp.ok) {
        let msg = "ZIP failed (HTTP " + resp.status + ")";
        try { msg = (await resp.json()).detail || msg; } catch { /* keep */ }
        throw new Error(msg);
      }
      return resp.blob();
    }
    if (mode === "relay") {
      const { buildZip } = await import("./zip.js");
      const { posts } = await parse(valid, source);
      return buildZip(posts, (u) => relayBlob(relay, u), onProgress);
    }
    throw new Error("No backend available");
  }

  function downloadHref(post, image) {
    if (mode === "server") {
      return server + "/api/image?url=" + encodeURIComponent(image.uri) +
        "&platform=" + post.platform;
    }
    return null; // relay mode downloads via blob (fetchThrough)
  }

  return { mode, server, relay, parse, zip, downloadHref };
}
