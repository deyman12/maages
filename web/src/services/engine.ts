// Data engine: talks to the local Maages server when reachable,
// otherwise falls back to a user-configured relay + in-browser parsers.
// No third-party public proxies: browser fetches of Meta pages are blocked
// by CORS, so a relay you control (or `python main.py --server`) is required.

import {
  parseFacebookImages, parseFacebookMeta,
  parseThreadsPost, parseInstagramPost, parsePinterestPin, facebookSetUrl,
} from "./parse";
import { classifyUrl, detectPlatform } from "./validate";
import { errorMessage } from "../lib/errors";
import type {
  Engine, ImageRef, ParseResult, Platform, Post, ZipResult,
  ServerImageDto, ServerPostDto, ServerErrorDto,
} from "../types/types";

const SERVER_KEY = "mi.serverBase";
const RELAY_KEY = "mi.relay";

const NO_BACKEND = "No backend available — run `python main.py --server`, "
  + "or set the API base / a personal relay URL in Settings.";

// Build-time configuration (Vite client env — always public; put no
// secrets here). VITE_API_BASE points a deployed UI at a remote backend.
// Static member access only: Vite does not substitute dynamic keys.
function envValue(key: "VITE_API_BASE" | "VITE_RELAY_URL"): string {
  const v: unknown = key === "VITE_API_BASE"
    ? import.meta.env.VITE_API_BASE
    : import.meta.env.VITE_RELAY_URL;
  return typeof v === "string" ? v.trim() : "";
}

// ---------- runtime validation for untrusted server payloads (P2.7) ----------
// Wire shapes are declared in types.ts (ServerParseDto); these readers turn
// unknown JSON into those DTOs, degrading junk to defaults instead of
// trusting it. The ServerErrorDto branch is what PostCard's error path shows.

const isObj = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null;
const str = (v: unknown): string | null => typeof v === "string" ? v : null;
const num = (v: unknown): number | null => typeof v === "number" ? v : null;

const POST_PLATFORMS: readonly string[] =
  ["facebook", "threads", "instagram", "pinterest", "unknown"];

function readServerImage(raw: unknown): ServerImageDto {
  const o = isObj(raw) ? raw : {};
  return {
    id: str(o.id) ?? "", index: num(o.index) ?? 0,
    width: num(o.width), height: num(o.height),
    uri: str(o.uri) ?? "",
  };
}

function readServerPost(raw: unknown): ServerPostDto | ServerErrorDto {
  const p = isObj(raw) ? raw : {};
  const error = str(p.error);
  if (error !== null) return { url: str(p.url) ?? "", error };
  return {
    platform: str(p.platform) ?? "unknown",
    sourceUrl: str(p.sourceUrl) ?? str(p.url) ?? "",
    canonicalUrl: str(p.canonicalUrl) ?? "",
    author: str(p.author) ?? "unknown",
    postId: str(p.postId) ?? "unknown",
    caption: str(p.caption), avatarUrl: str(p.avatarUrl),
    likes: num(p.likes), comments: num(p.comments), shares: num(p.shares),
    warning: str(p.warning),
    images: Array.isArray(p.images) ? p.images.map(readServerImage) : [],
  };
}

function normalizeServerPost(raw: unknown): Post {
  const dto = readServerPost(raw);
  if ("error" in dto) {
    return { platform: "unknown", author: "unknown", postId: "unknown",
      sourceUrl: dto.url, caption: null, avatarUrl: null, likes: null,
      comments: null, shares: null, warning: null, images: [],
      error: dto.error };
  }
  const platform = POST_PLATFORMS.includes(dto.platform)
    ? dto.platform as Post["platform"] : "unknown";
  return {
    platform, author: dto.author, postId: dto.postId,
    caption: dto.caption, avatarUrl: dto.avatarUrl, likes: dto.likes,
    comments: dto.comments, shares: dto.shares, warning: dto.warning,
    sourceUrl: dto.sourceUrl, canonicalUrl: dto.canonicalUrl,
    images: dto.images,
  };
}

export function getRelay(): string {
  // Per-user setting wins; VITE_RELAY_URL is the deployment-wide default
  // baked at build time (relay URLs are public info, never a secret).
  return localStorage.getItem(RELAY_KEY) || envValue("VITE_RELAY_URL") || "";
}

export function setRelay(tpl: string): void {
  if (tpl) localStorage.setItem(RELAY_KEY, tpl);
  else localStorage.removeItem(RELAY_KEY);
}

// ---------- relay setup (Settings wizard) ----------

// Turns what a user actually copies out of the Cloudflare dashboard — a
// bare worker URL — into the stored template form. Values that already
// carry a placeholder pass through untouched, so relays saved by older
// versions (or built by hand) keep working as-is.
export function normalizeRelayTemplate(raw: string): string {
  const tpl = raw.trim();
  if (!tpl) return "";
  if (tpl.includes("{url}") || tpl.includes("{_}")) return tpl;
  return tpl + (tpl.includes("?") ? "&" : "?") + "url={url}";
}

const RELAY_PROBE_TARGETS = [
  "https://www.facebook.com/",
  "https://www.instagram.com/",
];

// A relay proves itself by returning a *readable* response: the worker
// adds Access-Control-Allow-Origin only to successful proxied responses,
// so a resolved fetch means the relay fetched an allowlisted page and
// handed the body back. Worker error responses carry no CORS header, so
// a wrong URL or a dead worker rejects the fetch instead. The probe only
// ever asks for allowlisted platform homepages — it does not widen the
// worker's fail-closed surface.
export async function probeRelay(tpl: string): Promise<boolean> {
  if (!tpl) return false;
  for (const target of RELAY_PROBE_TARGETS) {
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 10000);
      await fetch(await relayTarget(tpl, target), { signal: ctrl.signal });
      clearTimeout(timer);
      return true;
    } catch { /* fall through to the next target */ }
  }
  return false;
}

export async function probeServer(base: string | null | undefined): Promise<boolean> {
  try {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 1800);
    const r = await fetch((base || "") + "/api/health", { signal: ctrl.signal });
    clearTimeout(timer);
    const j: unknown = await r.json();
    return isObj(j) && !!j.ok;
  } catch {
    return false;
  }
}

// Returns "" for same-origin, an absolute base for a configured server, or null.
// The API endpoint is never *assumed* to be the page origin: every candidate,
// including the origin and a build-time VITE_API_BASE, must answer /api/health.
export async function findServer(): Promise<string | null> {
  const saved = localStorage.getItem(SERVER_KEY);
  const envBase = envValue("VITE_API_BASE");
  const candidates = [saved, envBase || null,
    window.location.origin.startsWith("http")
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

// Parts as produced by the relay parsers in ./parse (loose by design;
// defaults here keep the domain Post total).
interface RelayPostParts {
  author?: string | null;
  postId?: string | null;
  caption?: string | null;
  avatarUrl?: string | null;
  likes?: number | null;
  comments?: number | null;
  shares?: number | null;
  quotes?: number | null;
  warning?: string | null;
  images?: ImageRef[];
}

function toPost(partial: RelayPostParts, url: string, plat: Platform): Post {
  return {
    platform: plat,
    author: partial.author || "unknown",
    postId: partial.postId || "unknown",
    sourceUrl: url,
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
        const data: unknown = await resp.json();
        const rawPosts = isObj(data) && Array.isArray(data.posts) ? data.posts : [];
        for (const p of rawPosts) posts.push(normalizeServerPost(p));
      } else if (mode === "relay") {
        for (const url of accepted) {
          try {
            posts.push(await localParseOne(url, relay, source));
          } catch (err: unknown) {
            posts.push({ platform: detectPlatform(url) || "unknown",
              author: "unknown", postId: "unknown", images: [], caption: null,
              avatarUrl: null, likes: null, comments: null, shares: null,
              warning: null, sourceUrl: url, error: errorMessage(err) });
          }
        }
      } else {
        throw new Error(NO_BACKEND);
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
        try {
          const body: unknown = await resp.json();
          const detail = isObj(body) ? str(body.detail) : null;
          if (detail) msg = detail;
        } catch { /* keep */ }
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
      const { buildZip, zipName } = await import("../features/downloads/zip");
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
    throw new Error(NO_BACKEND);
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
