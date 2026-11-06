// Data engine: talks to the local Maages server when reachable,
// otherwise falls back to a user-configured relay + in-browser parsers.
// No third-party public proxies: browser fetches of Meta pages are blocked
// by CORS, so a relay you control (or `python main.py --server`) is required.

import {
  parseFacebookImages, parseFacebookMeta,
  parseThreadsPost, parseInstagramPost, parsePinterestPin, facebookSetUrl,
} from "./parse";
import { classifyUrl, detectPlatform } from "./validate";
import type {
  Engine, ImageRef, ParseResult, Platform, Post, ZipResult,
} from "./types";

const SERVER_KEY = "mi.serverBase";
const RELAY_KEY = "mi.relay";

export function getRelay(): string {
  return localStorage.getItem(RELAY_KEY) || "";
}

export function setRelay(tpl: string): void {
  if (tpl) localStorage.setItem(RELAY_KEY, tpl);
  else localStorage.removeItem(RELAY_KEY);
}

export async function probeServer(base: string | null | undefined): Promise<boolean> {
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1800);
    const r = await fetch((base || "") + "/api/health", { signal: ctrl.signal });
    clearTimeout(timer);
    const j = await r.json();
    return !!(j && j.ok);
  } catch {
    return false;
  }
}

// Returns "" for same-origin, an absolute base for a configured server, or null.
export async function findServer(): Promise<string | null> {
  const saved = localStorage.getItem(SERVER_KEY);
  const candidates = [saved, window.location.origin.startsWith("http")
    ? window.location.origin : null, "http://127.0.0.1:8765"]
    .filter((v): v is string => !!v && v !== "null");
  for (const c of candidates) {
    if (await probeServer(c)) {
      localStorage.setItem(SERVER_KEY, c);
      return c;
    }
  }
  return null;
}

export function connectServer(base: string | null): void {
  localStorage.setItem(SERVER_KEY, base ?? "");
}

function normalizeServerPost(p: any): Post {
  return {
    platform: p.platform, author: p.author, postId: p.postId,
    caption: p.caption, avatarUrl: p.avatarUrl, likes: p.likes,
    comments: p.comments, shares: p.shares, warning: p.warning,
    sourceUrl: p.sourceUrl || p.url, canonicalUrl: p.canonicalUrl,
    error: p.error || undefined,
    images: (p.images || []).map((i: any) => ({ ...i })),
  };
}

function filenameFromDisposition(header: string | null): string | null {
  const m = header && /filename="?([^";]+)"?/i.exec(header);
  return m ? decodeURIComponent(m[1]) : null;
}

// ---------- relay (local-parser) mode ----------

async function relayTarget(relay: string, url: string): Promise<string> {
  return relay.includes("{url}")
    ? relay.replace("{url}", encodeURIComponent(url))
    : relay.replace("{_}", url);
}

async function relayFetch(relay: string, url: string): Promise<string> {
  const resp = await fetch(await relayTarget(relay, url));
  if (!resp.ok) throw new Error("Relay returned HTTP " + resp.status);
  return resp.text();
}

async function relayBlob(relay: string, url: string): Promise<Blob> {
  const resp = await fetch(await relayTarget(relay, url));
  if (!resp.ok) throw new Error("Relay returned HTTP " + resp.status);
  return resp.blob();
}

function toPost(partial: Record<string, any>, url: string, plat: Platform): Post {
  return {
    platform: plat,
    author: partial.author || "unknown",
    postId: partial.postId || "unknown",
    sourceUrl: url,
    canonicalUrl: partial.canonicalUrl,
    caption: partial.caption ?? null,
    avatarUrl: partial.avatarUrl ?? null,
    likes: partial.likes ?? null,
    comments: partial.comments ?? null,
    shares: partial.shares ?? null,
    quotes: partial.quotes ?? null,
    warning: partial.warning ?? null,
    images: partial.images || [],
  };
}

async function localParseOne(url: string, relay: string, platform: Platform | null): Promise<Post> {
  const plat = platform || detectPlatform(url);
  if (!plat) throw new Error("Unsupported URL: " + url);
  const html = await relayFetch(relay, url);
  if (plat === "facebook") {
    const meta = parseFacebookMeta(url, html);
    if (!meta.storyFbid) throw new Error("story_fbid not found (removed or age-restricted post)");
    const setHtml = await relayFetch(relay, facebookSetUrl(meta.storyFbid));
    return toPost({ ...meta, postId: meta.storyFbid, comments: null, shares: null,
      images: parseFacebookImages(setHtml) }, url, plat);
  }
  if (plat === "threads") {
    const t = parseThreadsPost(html);
    return toPost({ ...t, comments: null, shares: t.quotes }, url, plat);
  }
  if (plat === "pinterest") {
    return toPost(parsePinterestPin(html, url), url, plat);
  }
  const clean = url.split("?")[0];
  const igHtml = clean === url ? html : await relayFetch(relay, clean);
  return toPost(parseInstagramPost(igHtml, clean), url, plat);
}

// ---------- public engine API ----------

export function createEngine(
  opts: { serverBase: string | null; relay: string },
): Engine {
  const server = opts.serverBase;
  const relay = opts.relay;
  const mode: Engine["mode"] = server !== null ? "server"
    : relay ? "relay" : "none";

  async function parse(urls: string[], source: Platform | null): Promise<ParseResult> {
    // Shape-check first so junk never reaches the network; rejected URLs are
    // reported inline (App chip), not as result cards.
    const classified = urls.map((u) => ({ url: u, info: classifyUrl(u, source) }));
    const rejected = classified.filter((c) => !c.info.valid)
      .map((c) => ({ url: c.url, reason: c.info.reason! }));
    const accepted = classified.filter((c) => c.info.valid).map((c) => c.url);

    const posts: Post[] = [];
    if (accepted.length) {
      if (mode === "server") {
        const resp = await fetch(server + "/api/parse", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ urls: accepted, source: source || null }),
        });
        if (!resp.ok) throw new Error("Server HTTP " + resp.status +
          (resp.status === 403 ? " (blocked?)" : ""));
        const data = await resp.json();
        for (const p of data.posts) posts.push(normalizeServerPost(p));
      } else if (mode === "relay") {
        for (const url of accepted) {
          try {
            posts.push(await localParseOne(url, relay, source));
          } catch (err: any) {
            posts.push({ platform: detectPlatform(url) || "unknown",
              author: "unknown", postId: "unknown", images: [], caption: null,
              avatarUrl: null, likes: null, comments: null, shares: null,
              warning: null, sourceUrl: url, error: String(err?.message || err) });
          }
        }
      } else {
        throw new Error("No backend available");
      }
    }
    return { posts, rejected };
  }

  async function zip(
    urls: string[], source: Platform | null,
    onProgress?: (done: number, total: number) => void,
  ): Promise<ZipResult> {
    const valid = urls.filter((u) => classifyUrl(u, source).valid);
    if (!valid.length) throw new Error("No valid post URLs to pack.");
    if (mode === "server") {
      const resp = await fetch(server + "/api/zip", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ urls: valid, source: source || null }),
      });
      if (!resp.ok) {
        let msg = "ZIP failed (HTTP " + resp.status + ")";
        try { msg = (await resp.json()).detail || msg; } catch { /* keep */ }
        throw new Error(msg);
      }
      const body = await resp.blob();
      return {
        blob: body,
        filename: filenameFromDisposition(resp.headers.get("Content-Disposition"))
          || "maages_download.zip",
        failed: parseInt(resp.headers.get("X-Zip-Errors") || "0", 10) || 0,
        cancelled: false,
      };
    }
    if (mode === "relay") {
      const { buildZip, zipName } = await import("./zip");
      const { posts } = await parse(valid, source);
      const packed = posts.filter((p) => !p.error && p.images.length);
      if (!packed.length) throw new Error("No images found to pack.");
      const res = await buildZip(packed, (u) => relayBlob(relay, u),
                                onProgress);
      if (res.ok === 0) {
        throw new Error("Every image fetch failed — nothing packed.");
      }
      return { blob: res.blob, filename: zipName(packed),
               failed: res.failed, cancelled: res.cancelled };
    }
    throw new Error("No backend available");
  }

  function downloadHref(post: Post, image: ImageRef): string | null {
    if (mode === "server") {
      const name = `${image.id}_${String(image.index).padStart(2, "0")}`;
      return server + "/api/image?url=" + encodeURIComponent(image.uri) +
        "&platform=" + post.platform + "&name=" + encodeURIComponent(name);
    }
    return null; // relay mode downloads via blob (saveBlob)
  }

  return { mode, parse, zip, downloadHref };
}
