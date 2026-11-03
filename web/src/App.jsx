import { useCallback, useEffect, useMemo, useState } from "react";
import {
  FiSun, FiMoon, FiDownloadCloud, FiPackage, FiSettings, FiX, FiRefreshCw,
  FiAlertCircle, FiServer,
} from "react-icons/fi";
import { SiFacebook, SiThreads, SiInstagram } from "react-icons/si";
import { createEngine, findServer, probeServer, connectServer, getRelay, setRelay } from "./lib/engine.js";
import { classifyUrl } from "./lib/validate.js";
import { saveBlob } from "./lib/zip.js";
import PostCard from "./PostCard.jsx";

const SOURCES = [
  { key: null, label: "Auto", icon: null },
  { key: "facebook", label: "Facebook", icon: SiFacebook },
  { key: "threads", label: "Threads", icon: SiThreads },
  { key: "instagram", label: "Instagram", icon: SiInstagram },
];

function useTheme() {
  const [dark, setDark] = useState(() =>
    document.documentElement.classList.contains("dark"));
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("mi.theme", dark ? "dark" : "light");
  }, [dark]);
  return [dark, setDark];
}

export default function App() {
  const [dark, setDark] = useTheme();
  const [urlsText, setUrlsText] = useState("");
  const [source, setSource] = useState(null);
  const [posts, setPosts] = useState([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [serverBase, setServerBase] = useState(undefined); // undefined = probing
  const [relay, setRelayTpl] = useState(() => getRelay());
  const [showSettings, setShowSettings] = useState(false);
  const [serverDraft, setServerDraft] = useState("");
  const [relayDraft, setRelayDraft] = useState(relay);

  const refreshConnection = useCallback(async () => {
    const found = await findServer();
    setServerBase(found);
    return found;
  }, []);

  useEffect(() => { refreshConnection(); }, [refreshConnection]);

  const engine = useMemo(
    () => createEngine({ serverBase: serverBase ?? null, relay }),
    [serverBase, relay]);

  const urls = useMemo(
    () => urlsText.split(/[\n,\s]+/).map((u) => u.trim()).filter((u) => u.startsWith("http")),
    [urlsText]);
  const classified = useMemo(
    () => urls.map((u) => ({ url: u, ...classifyUrl(u, source) })),
    [urls, source]);
  const validCount = classified.filter((c) => c.valid).length;
  const validUrls = useMemo(
    () => classified.filter((c) => c.valid).map((c) => c.url), [classified]);
  const invalid = classified.filter((c) => !c.valid);
  const imageTotal = useMemo(
    () => posts.reduce((n, p) => n + (p.images?.length || 0), 0), [posts]);

  const status = serverBase !== null && serverBase !== undefined
    ? { tone: "ok", label: "Connected" }
    : relay ? { tone: "warn", label: "Relay" }
      : serverBase === undefined ? { tone: "idle", label: "Probing…" }
        : { tone: "off", label: "Offline" };

  async function doFetch() {
    if (!validCount) { setError(validUrls.length ? "None of the pasted URLs are valid post links." : "Paste at least one post URL."); return; }
    setError(""); setBusy("Fetching posts…");
    try {
      const found = await refreshConnection();
      const active = createEngine({ serverBase: found ?? null, relay });
      const { posts: result } = await active.parse(validUrls, source);
      setPosts(result);
      if (result.length && result.every((p) => p.error)) {
        setError("None of the posts could be parsed — see cards below.");
      }
    } catch (err) {
      setError(String(err.message || err));
    } finally { setBusy(""); }
  }

  async function doZip(list) {
    setError(""); setBusy("Building ZIP…");
    try {
      const targets = list || validUrls;
      const blob = await engine.zip(targets, source);
      saveBlob(blob, "meta-images.zip");
    } catch (err) {
      setError(String(err.message || err));
    } finally { setBusy(""); }
  }

  function applySettings() {
    const base = serverDraft.trim().replace(/\/+$/, "");
    if (base) {
      connectServer(base);
      probeServer(base).then((ok) => setServerBase(ok ? base : null));
    } else {
      connectServer(null);
      refreshConnection();
    }
    setRelay(relayDraft.trim());
    setRelayTpl(relayDraft.trim());
    setShowSettings(false);
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="mx-auto w-full max-w-6xl px-4 sm:px-8 pt-6 pb-2 flex items-center justify-end gap-2">
        <span className={`neu-inset-sm px-3 py-1.5 text-xs font-medium ${status.tone === "ok" ? "text-emerald-500" : status.tone === "warn" ? "text-amber-500" : status.tone === "off" ? "text-rose-400" : "text-muted"}`}>
          {status.label}
        </span>
        <button className="neu-btn w-10 h-10 grid place-items-center" onClick={() => setShowSettings(true)} aria-label="Settings">
          <FiSettings />
        </button>
        <button className="neu-btn w-10 h-10 grid place-items-center" onClick={() => setDark(!dark)} aria-label="Toggle theme">
          {dark ? <FiSun /> : <FiMoon />}
        </button>
      </header>

      <main className="flex-1 px-4 sm:px-8 py-4 max-w-6xl w-full mx-auto space-y-6">
        <section className="neu p-5 sm:p-7 space-y-4">
          <div className="flex items-center gap-3">
            <div className="neu-sm grid place-items-center w-12 h-12 shrink-0">
              <svg viewBox="0 0 64 64" className="w-7 h-7" aria-hidden>
                <path d="M16 46V18l16 15 16-15v28" fill="none" stroke="#3b82f6"
                  strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </div>
            <div className="min-w-0">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight">meta-images</h1>
              <p className="text-xs text-muted">every image · one ZIP · no login</p>
            </div>
          </div>
          <textarea
            className="neu-inset w-full min-h-28 sm:min-h-32 p-4 text-sm outline-none resize-y placeholder:text-[color:var(--muted)] bg-transparent"
            placeholder={"Paste post URLs — one per line\n\nhttps://www.facebook.com/…\nhttps://www.threads.com/share/…\nhttps://www.instagram.com/p/…"}
            value={urlsText}
            onChange={(e) => setUrlsText(e.target.value)}
          />
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex gap-1.5 flex-wrap">
              {SOURCES.map((s) => (
                <button key={s.label}
                  className={`neu-btn px-3.5 py-2 text-xs font-medium flex items-center gap-1.5 ${source === s.key ? "text-accent" : ""}`}
                  aria-pressed={source === s.key}
                  onClick={() => setSource(s.key)}>
                  {s.icon && <s.icon className="w-3.5 h-3.5" />}
                  {s.label}
                </button>
              ))}
            </div>
            <div className="ml-auto flex gap-2">
              <button className="neu-btn px-3.5 py-2 sm:px-4 sm:py-2.5 text-xs sm:text-sm font-semibold flex items-center gap-2"
                onClick={doFetch} disabled={!!busy}>
                {busy ? <FiRefreshCw className="animate-spin" /> : <FiDownloadCloud />}
                {busy || "Fetch"}
              </button>
              <button className="neu-btn px-3.5 py-2 sm:px-4 sm:py-2.5 text-xs sm:text-sm font-semibold flex items-center gap-2 text-accent"
                onClick={() => doZip()} disabled={!!busy || !validCount}>
                <FiPackage /> ZIP {imageTotal ? `(${imageTotal})` : ""}
              </button>
            </div>
          </div>
          {urls.length > 0 && (
            <div className="text-xs flex flex-wrap gap-x-3 gap-y-1">
              <span className="text-muted">{validCount}/{urls.length} URL{urls.length > 1 ? "s" : ""} valid</span>
              {invalid.map((c) => (
                <span key={c.url} className="text-rose-400 break-all">✕ {c.url} — {c.reason}</span>
              ))}
            </div>
          )}
        </section>

        {serverBase === null && !relay && (
          <section className="neu p-5 sm:p-6 flex gap-4 items-start">
            <FiAlertCircle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
            <div className="text-sm space-y-2">
              <p className="font-semibold">No backend connected</p>
              <p className="text-muted">
                Browsers can't read Facebook/Threads/Instagram responses directly (CORS),
                so this page needs a backend you control. Run this in the project:
              </p>
              <code className="neu-inset-sm block px-3 py-2 text-xs">python main.py --server</code>
              <p className="text-muted">
                then <button className="text-accent font-medium underline-offset-2 hover:underline" onClick={refreshConnection}>reconnect</button>
                {" "}to <b>http://127.0.0.1:8765</b> — or paste your own relay URL in
                {" "}<button className="text-accent font-medium underline-offset-2 hover:underline" onClick={() => setShowSettings(true)}>settings</button>.
              </p>
            </div>
          </section>
        )}

        {error && (
          <div className="neu p-4 text-sm text-rose-400 flex items-center gap-3">
            <FiX className="shrink-0" onClick={() => setError("")} />
            <span className="flex-1">{error}</span>
          </div>
        )}

        {posts.length > 0 && (
          <section className="grid gap-5 md:grid-cols-2">
            {posts.map((p, i) => (
              <PostCard key={p.sourceUrl + i} post={p} engine={engine} onZipOne={doZip} busy={!!busy} />
            ))}
          </section>
        )}
      </main>

      <footer className="px-4 py-6 text-center text-xs text-muted">
        meta-images v0.4.0 · MIT licensed · crafted by{" "}
        <a href="https://github.com/motebaya" className="text-accent font-semibold hover:underline" rel="noreferrer">motebaya</a>
      </footer>

      {showSettings && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" onClick={() => setShowSettings(false)}>
          <div className="neu w-full max-w-md p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
            <h2 className="font-bold flex items-center gap-2"><FiServer /> Backend</h2>
            <label className="block text-xs text-muted space-y-1.5">
              Local server URL (leave empty to auto-detect)
              <input className="neu-inset-sm w-full p-3 text-sm outline-none bg-transparent"
                placeholder="http://127.0.0.1:8765"
                value={serverDraft} onChange={(e) => setServerDraft(e.target.value)} />
            </label>
            <label className="block text-xs text-muted space-y-1.5">
              Personal relay template (optional, {'{url}'} = encoded target)
              <input className="neu-inset-sm w-full p-3 text-sm outline-none bg-transparent"
                placeholder="https://your-worker.workers.dev/?url={url}"
                value={relayDraft} onChange={(e) => setRelayDraft(e.target.value)} />
            </label>
            <div className="flex justify-end gap-2 pt-1">
              <button className="neu-btn px-4 py-2 text-sm" onClick={() => setShowSettings(false)}>Cancel</button>
              <button className="neu-btn px-4 py-2 text-sm text-accent font-semibold" onClick={applySettings}>Apply</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
