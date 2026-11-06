// meta-images CORS relay — deploy free on Cloudflare Workers (or any edge).
// Personal relay for the static GitHub Pages UI: it may fetch ONLY the pages
// and CDN assets of the supported platforms, with validation on every
// redirect hop. Fails closed; it is not an open proxy.
//
//   npm i -g wrangler && wrangler deploy        (after `wrangler init`)
//   then paste your worker URL into the app's "proxy settings".
//
// Deployment model: this worker is private/self-hosted — treat its URL as
// a secret (unlisted). CORS `*` is transport plumbing, NOT authentication.
// To restrict it to your own Pages origin, set ALLOW_ORIGIN below.

const ALLOWED_HOST_SUFFIXES = [
  "facebook.com", "instagram.com", "threads.com",
  "fbcdn.net", "cdninstagram.com",
  "pinterest.com", "pin.it", "pinimg.com",
];
// Pinterest ccTLDs served by the relay (subdomains allowed). Unknown ccTLDs
// are rejected here on purpose (fail closed) even though the Python CLI
// accepts any ccTLD; extend this list deliberately.
const PINTEREST_TLDS = new Set([
  "com", "co.uk", "de", "fr", "es", "it", "ca", "au", "nl", "pl", "br",
  "in", "jp", "kr", "mx", "se", "dk", "fi", "no", "ch", "at", "be", "pt",
]);

const MAX_REDIRECTS = 5;
const MAX_BYTES = 26 * 1024 * 1024;
const TIMEOUT_MS = 30000;
const ALLOW_ORIGIN = "*"; // e.g. "https://<owner>.github.io" to lock it down

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " +
  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";

export function hostAllowed(host) {
  const h = String(host || "").toLowerCase().replace(/\.$/, "");
  if (!/^[a-z0-9.-]+$/.test(h)) return false;
  for (const suffix of ALLOWED_HOST_SUFFIXES) {
    if (h === suffix || h.endsWith("." + suffix)) return true;
  }
  const parts = h.split(".");
  for (let i = 0; i < parts.length - 1; i++) {
    if (parts[i] !== "pinterest") continue;
    const tld = parts.slice(i + 1).join(".");
    if (PINTEREST_TLDS.has(tld)) return true; // subdomains precede it: fine
  }
  return false;
}

export function validateTarget(raw) {
  let u;
  try {
    u = new URL(raw);
  } catch {
    return { error: "malformed URL", status: 400 };
  }
  if (u.protocol !== "https:") return { error: "https only", status: 403 };
  if (u.username || u.password) return { error: "credentials in URL", status: 403 };
  if (u.port && u.port !== "443") return { error: "non-standard port", status: 403 };
  if (!hostAllowed(u.hostname)) return { error: "host not allowed", status: 403 };
  return { url: u };
}

async function boundedBody(resp) {
  const len = Number(resp.headers.get("content-length") || 0);
  if (len && len > MAX_BYTES) return { error: "response too large", status: 413 };
  const buf = await resp.arrayBuffer();
  if (buf.byteLength > MAX_BYTES) return { error: "response too large", status: 413 };
  return { buf };
}

export default {
  async fetch(request) {
    const target = new URL(request.url).searchParams.get("url");
    if (!target) return new Response("missing ?url", { status: 400 });

    let current;
    let ok = validateTarget(target);
    if (ok.error) return new Response(ok.error, { status: ok.status });
    current = ok.url;

    let upstream;
    for (let hop = 0; ; hop++) {
      try {
        upstream = await fetch(current.toString(), {
          redirect: "manual",
          headers: { "user-agent": UA, "accept-language": "en-US,en;q=0.9" },
          signal: AbortSignal.timeout(TIMEOUT_MS),
        });
      } catch {
        return new Response("upstream fetch failed", { status: 502 });
      }
      if ([301, 302, 303, 307, 308].includes(upstream.status)) {
        const loc = upstream.headers.get("location");
        if (!loc) return new Response("redirect loop broken", { status: 502 });
        if (hop >= MAX_REDIRECTS) return new Response("too many redirects", { status: 502 });
        ok = validateTarget(new URL(loc, current).toString());
        if (ok.error) return new Response("redirect target " + ok.error, { status: ok.status });
        current = ok.url;
        continue;
      }
      break;
    }

    const body = await boundedBody(upstream);
    if (body.error) return new Response(body.error, { status: body.status });
    return new Response(body.buf, {
      status: upstream.status,
      headers: {
        "access-control-allow-origin": ALLOW_ORIGIN,
        "content-type": upstream.headers.get("content-type") || "text/html",
        "cache-control": "no-store",
      },
    });
  },
};
