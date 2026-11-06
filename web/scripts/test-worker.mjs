// Deterministic tests for the Cloudflare relay worker's host/redirect
// policy. Mocks global fetch — no network, no wrangler needed.
// Usage: node web/scripts/test-worker.mjs
import worker, { hostAllowed, validateTarget } from "../worker/meta-images-proxy.worker.js";

let failed = 0;
function check(name, cond) {
  console.log((cond ? "PASS " : "FAIL ") + name);
  if (!cond) failed++;
}

// ---- host boundary (pure) ----
const allow = [
  "facebook.com", "www.facebook.com", "m.facebook.com", "web.facebook.com",
  "instagram.com", "scontent-lax7-1.xx.fbcdn.net", "cdninstagram.com",
  "www.threads.com", "i.pinimg.com", "pinimg.com", "pin.it",
  "id.pinterest.com", "pinterest.com", "pinterest.co.uk", "fr.pinterest.de",
];
const deny = [
  "evilinstagram.com", "instagram.com.evil.io", "fbcdn.net.attacker.example",
  "pinterest.evil.com", "pinterest.com.attacker.example",
  "threads.co", "notthreads.com", "pinimg.com.othersite.net",
];
for (const h of allow) check("hostAllowed: " + h, hostAllowed(h) === true);
for (const h of deny) check("hostDenied: " + h, hostAllowed(h) === false);

// ---- URL-level policy (pure) ----
check("http rejected", validateTarget("http://i.pinimg.com/a.jpg").status === 403);
check("credentials rejected", validateTarget("https://a@i.pinimg.com/x").status === 403);
check("odd port rejected", validateTarget("https://i.pinimg.com:8443/x").status === 403);
check("malformed rejected", validateTarget("not a url").status === 400);
check("good url accepted", validateTarget("https://i.pinimg.com/a.jpg").url !== undefined);

// ---- handler behavior with mocked upstream ----
function mockFetch(script) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push(String(url));
    const step = script[String(url)];
    if (!step) throw new Error("unexpected upstream fetch: " + url);
    if (step.status && [301, 302, 303, 307, 308].includes(step.status)) {
      return new Response(null, { status: step.status, headers: { location: step.location } });
    }
    return new Response(step.body ?? "hello", {
      status: step.status ?? 200,
      headers: { "content-type": step.type ?? "text/html" },
    });
  };
  return calls;
}

async function proxy(url) {
  return worker.fetch(new Request("https://worker.test/?url=" + encodeURIComponent(url)));
}

const req1 = await proxy("https://evilinstagram.com/x.jpg");
check("handler blocks lookalike host", req1.status === 403);

const script1 = {
  "https://ok.pinimg.com/a.jpg": { status: 302, location: "https://169.254.169.254/meta" },
};
const calls1 = mockFetch(script1);
const req2 = await proxy("https://ok.pinimg.com/a.jpg");
check("handler blocks redirect to non-allowlisted host", req2.status === 403);
check("evil redirect target never fetched", calls1.length === 1);

const script2 = {
  "https://a.pinimg.com/1.jpg": { status: 301, location: "https://b.pinimg.com/2.jpg" },
  "https://b.pinimg.com/2.jpg": { body: "IMAGEBYTES" },
};
const calls2 = mockFetch(script2);
const req3 = await proxy("https://a.pinimg.com/1.jpg");
check("valid redirect chain proxied", req3.status === 200 && (await req3.text()) === "IMAGEBYTES");
check("both hops fetched in order", calls2.length === 2);

// redirect loop
const script3 = {};
for (let i = 0; i <= 6; i++) script3["https://l.pinimg.com/" + i] = { status: 302, location: "https://l.pinimg.com/" + (i + 1) };
mockFetch(script3);
const req4 = await proxy("https://l.pinimg.com/0");
check("redirect chain bounded", req4.status === 502);

// missing target + non-https
check("missing url param", (await proxy("")).status === 400);

process.exit(failed ? 1 : 0);
