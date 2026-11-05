// meta-images CORS relay — deploy free on Cloudflare Workers (or any edge).
// Restricts itself to the supported platforms' hosts so it can't be abused
// as an open proxy.
//
//   npm i -g wrangler && wrangler deploy        (after `wrangler init`)
//   then paste your worker URL into the app's "proxy settings".

const ALLOWED =
  /(facebook\.com|instagram\.com|threads\.com|fbcdn\.net|cdninstagram\.com|pinterest\.[a-z.]+|pin\.it|pinimg\.com)$/i;

const UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " +
  "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36";

export default {
  async fetch(request) {
    const target = new URL(request.url).searchParams.get("url");
    if (!target) return new Response("missing ?url", { status: 400 });
    const host = new URL(target).hostname;
    if (!ALLOWED.test(host)) return new Response("host not allowed", { status: 403 });

    const upstream = await fetch(target, {
      redirect: "follow",
      headers: { "user-agent": UA, "accept-language": "en-US,en;q=0.9" },
    });
    return new Response(upstream.body, {
      status: upstream.status,
      headers: {
        "access-control-allow-origin": "*",
        "content-type": upstream.headers.get("content-type") || "text/html",
        "cache-control": "no-store",
      },
    });
  },
};
