import React, { useEffect, useMemo, useRef, useState } from "react";
import { makeFetcher } from "./lib/proxy.js";
import { detectPlatform, grabPost, extFromContentType, imageFileName } from "./lib/grab.js";
import { buildZip, saveBlob } from "./lib/zip.js";
import PostCard from "./PostCard.jsx";

const EXAMPLES = [
  "https://web.facebook.com/share/p/1J4E7insiY/",
  "https://web.facebook.com/share/p/1ByunTmFv5/",
  "https://www.threads.com/share/IacmJJkA6",
];

export default function App() {
  const [text, setText] = useState("");
  const [proxyCfg, setProxyCfg] = useState(
    () => localStorage.getItem("mi_proxy") || "");
  const [showSettings, setShowSettings] = useState(false);
  const [posts, setPosts] = useState([]);
  const [busy, setBusy] = useState(false);
  const [zip, setZip] = useState(null); // {done,total} | null
  const abort = useRef(null);

  useEffect(() => localStorage.setItem("mi_proxy", proxyCfg), [proxyCfg]);

  const urls = useMemo(
    () => [...new Set(text.split(/\s+/).map((u) => u.trim()).filter((u) => u.startsWith("http")))],
    [text]);
  const fetcher = useMemo(() => makeFetcher(proxyCfg), [proxyCfg]);

  async function onParse() {
    if (!urls.length || busy) return;
    setBusy(true);
    setPosts(urls.map((u) => ({ url: u, status: "loading" })));
    const results = await Promise.allSettled(
      urls.map((u) => grabPost(u, fetcher)));
    setPosts(results.map((r, i) => r.status === "fulfilled"
      ? { url: urls[i], status: "ok", post: r.value }
      : { url: urls[i], status: "error", error: String(r.reason?.message || r.reason) }));
    setBusy(false);
  }

  const okPosts = posts.filter((p) => p.status === "ok").map((p) => p.post);

  async function onImage(post, image) {
    const blob = await fetcher(image.uri, { as: "blob" });
    saveBlob(blob, imageFileName(image, extFromContentType(blob.type)));
  }

  async function onZip(selected) {
    setZip({ done: 0, total: 0 });
    try {
      const blob = await buildZip(selected, fetcher,
        (done, total) => setZip({ done, total }));
      saveBlob(blob, "meta-images.zip");
    } finally {
      setZip(null);
    }
  }

  return (
    <div className="min-h-screen text-slate-200">
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_at_top,rgba(124,58,237,.18),transparent_55%),radial-gradient(ellipse_at_bottom_left,rgba(34,211,238,.10),transparent_50%)]" />
      <div className="relative mx-auto max-w-5xl px-4 pb-24">

        <header className="pt-14 pb-10 text-center">
          <h1 className="text-4xl font-black tracking-tight">
            <span className="bg-gradient-to-r from-violet-400 via-fuchsia-400 to-cyan-300 bg-clip-text text-transparent">
              meta-images
            </span>
          </h1>
          <p className="mt-3 text-slate-400">
            Grab <b className="text-slate-200">every</b> image from public Facebook,
            Threads &amp; Instagram posts — in one batch, as one ZIP.
            <br className="hidden sm:block" />
            No login. No server. Nothing to install.
          </p>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs">
            {["facebook", "threads", "instagram"].map((p) => (
              <span key={p} className="rounded-full border border-slate-700 bg-slate-800/60 px-3 py-1 uppercase tracking-wider text-slate-300">{p}</span>
            ))}
          </div>
        </header>

        <section className="rounded-2xl border border-slate-700/60 bg-slate-900/70 p-4 shadow-2xl shadow-violet-950/40 backdrop-blur">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={4}
            spellCheck={false}
            placeholder={"Paste post URLs — one per line…\n" + EXAMPLES[0]}
            className="scroll-thin w-full resize-y rounded-xl border border-slate-700/60 bg-slate-950/70 p-3 font-mono text-sm text-slate-200 placeholder-slate-600 outline-none focus:border-violet-500"
          />
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <button
              onClick={onParse}
              disabled={busy || !urls.length}
              className="rounded-xl bg-gradient-to-r from-violet-600 to-fuchsia-600 px-6 py-2.5 text-sm font-bold text-white shadow-lg shadow-violet-900/50 transition hover:brightness-110 disabled:opacity-40">
              {busy ? "Scanning…" : `Parse ${urls.length || ""} URL${urls.length > 1 ? "s" : ""}`}
            </button>
            <button onClick={() => setText(EXAMPLES.join("\n"))}
              className="text-xs text-slate-400 underline-offset-2 hover:text-cyan-300 hover:underline">
              load examples
            </button>
            <button onClick={() => setShowSettings((v) => !v)}
              className="ml-auto text-xs text-slate-400 hover:text-slate-200">
              {showSettings ? "hide" : "proxy settings"} ⚙
            </button>
            <span className="text-xs text-slate-500">{urls.length ? `${urls.length} url(s)` : ""}</span>
          </div>
          {showSettings && (
            <div className="mt-3 rounded-xl border border-slate-700/60 bg-slate-950/60 p-3">
              <label className="mb-1 block text-xs font-semibold text-slate-400">
                Custom CORS proxies (one per line, <code className="text-cyan-300">{"{url}"}</code> placeholder)
              </label>
              <textarea value={proxyCfg} onChange={(e) => setProxyCfg(e.target.value)}
                rows={3} spellCheck={false}
                placeholder={"https://my-worker.example.com/?url={url}"}
                className="w-full rounded-lg border border-slate-700/60 bg-slate-900 p-2 font-mono text-xs text-slate-300 outline-none focus:border-cyan-500" />
              <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                Static pages cannot call Meta directly (CORS), so requests are relayed
                through a CORS proxy. Public defaults are shared and rate-limited —
                for speed and reliability deploy your own 20-line Cloudflare Worker
                (see README). Custom entries are tried first.
              </p>
            </div>
          )}
        </section>

        {zip && (
          <div className="fixed inset-x-0 bottom-0 z-50 border-t border-violet-500/30 bg-slate-900/95 px-4 py-3 backdrop-blur">
            <div className="mx-auto flex max-w-5xl items-center gap-4 text-sm">
              <span className="font-semibold text-violet-300">Packing ZIP…</span>
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-800">
                <div className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400 transition-all"
                  style={{ width: zip.total ? `${(zip.done / zip.total) * 100}%` : "30%" }} />
              </div>
              <span className="font-mono text-xs text-slate-400">{zip.done}/{zip.total || "?"}</span>
            </div>
          </div>
        )}

        <section className="mt-8 space-y-6">
          {posts.map((p, i) => (
            <PostCard key={p.url + i} result={p} busy={!!zip}
              onImage={(img) => onImage(p.post, img)}
              onZip={(selected) => onZip(selected)} />
          ))}
        </section>

        <footer className="mt-16 text-center text-xs text-slate-600">
          meta-images · MIT licensed · inspired by{" "}
          <span className="text-slate-500">fbimages-cli</span> · public posts only,
          respect creators' rights
        </footer>
      </div>
    </div>
  );
}
