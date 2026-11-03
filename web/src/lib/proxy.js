// Proxied fetching. Browsers cannot fetch facebook.com/threads.com directly
// (CORS), so a static SPA must relay through a CORS proxy. The first working
// proxy wins; users can override or add their own (self-hosted = fastest).

const DEFAULT_PROXIES = [
  (u) => `https://api.allorigins.win/raw?url=${encodeURIComponent(u)}`,
  (u) => `https://corsproxy.io/?${encodeURIComponent(u)}`,
];

export function makeFetcher(customList) {
  const chain = [];
  if (customList) {
    for (const tpl of customList.split("\n").map((s) => s.trim()).filter(Boolean)) {
      if (tpl.includes("{url}")) chain.push((u) => tpl.replace("{url}", encodeURIComponent(u)));
    }
  }
  chain.push(...DEFAULT_PROXIES);
  let preferred = 0;

  return async function fetchThrough(url, { as = "text" } = {}) {
    const order = [
      ...chain.slice(preferred),
      ...chain.slice(0, preferred),
    ];
    let lastError = null;
    for (let i = 0; i < order.length; i++) {
      const proxied = order[i](url);
      try {
        const resp = await fetch(proxied, { signal: AbortSignal.timeout(45000) });
        if (!resp.ok) throw new Error(`proxy HTTP ${resp.status}`);
        const result = as === "blob" ? await resp.blob() : await resp.text();
        if (typeof result === "string" && result.length < 2048)
          throw new Error("suspiciously small payload");
        if (as === "blob" && result.size < 1024)
          throw new Error("suspiciously small image");
        preferred = chain.indexOf(order[i]);
        return result;
      } catch (err) {
        lastError = err;
      }
    }
    throw new Error(`all proxies failed for ${url.split("?")[0]} (${lastError})`);
  };
}
