import { useMemo, useState } from "react";
import {
  FiSun, FiMoon, FiDownloadCloud, FiPackage, FiSettings, FiX, FiRefreshCw,
  FiAlertCircle, FiClock, FiGithub, FiList, FiGrid, FiZap,
} from "react-icons/fi";
import { FaCopyright, FaImages, FaListAlt } from "react-icons/fa";
import { SiFacebook, SiThreads, SiInstagram, SiPinterest } from "react-icons/si";
import type { IconType } from "react-icons";
import { classifyUrl } from "../services/validate";
import type { Platform, ViewStyle } from "../types/types";
import { useTheme } from "../lib/useTheme";
import { useViewStyle } from "../lib/useViewStyle";
import { useConnection } from "../features/settings/useConnection";
import { useHistory } from "../features/history/useHistory";
import { useExtraction } from "../features/extraction/useExtraction";
import { useDownloads } from "../features/downloads/useDownloads";
import PostCard from "../features/viewer/PostCard";
import HistoryModal from "../features/history/HistoryModal";
import ProgressSection from "../components/ProgressSection";
import SettingsModal from "../features/settings/SettingsModal";

const SOURCES: { key: Platform | null; label: string; icon: IconType }[] = [
  { key: null, label: "Auto", icon: FiZap },
  { key: "facebook", label: "Facebook", icon: SiFacebook },
  { key: "threads", label: "Threads", icon: SiThreads },
  { key: "instagram", label: "Instagram", icon: SiInstagram },
  { key: "pinterest", label: "Pinterest", icon: SiPinterest },
];

const VIEW_META: Record<ViewStyle, { label: string; icon: IconType }> = {
  carousel: { label: "Carousel", icon: FaImages },
  compact: { label: "Compact", icon: FaListAlt },
  list: { label: "List", icon: FiList },
  grid: { label: "Grid", icon: FiGrid },
};

export default function App() {
  const [dark, setDark] = useTheme();
  const { view, cycleView } = useViewStyle();
  const { serverBase, relay, engine, refreshConnection,
    applyBackend, applyRelay, verifyRelay } = useConnection();
  const history = useHistory();

  const [urlsText, setUrlsText] = useState("");
  const [source, setSource] = useState<Platform | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [serverDraft, setServerDraft] = useState("");
  const [relayDraft, setRelayDraft] = useState(relay);

  const urls = useMemo(
    () => urlsText.split(/[\n,\s]+/).map((u) => u.trim()).filter((u) => u.startsWith("http")),
    [urlsText]);
  const classified = useMemo(
    () => urls.map((u) => classifyUrl(u, source)),
    [urls, source]);
  const validCount = classified.filter((c) => c.valid).length;
  const validUrls = useMemo(
    () => classified.filter((c) => c.valid).map((c) => c.url), [classified]);

  const extraction = useExtraction({
    source, validUrls, validCount, classified, relay,
    refreshConnection,
    recordHistory: history.record, setError, setBusy,
  });
  const { doZip } = useDownloads({
    engine, source, validUrls,
    recordHistory: history.record, setError, setBusy,
  });
  const { posts, prog } = extraction;

  const invalid = classified.filter((c) => !c.valid);
  const imageTotal = useMemo(
    () => posts.reduce((n, p) => n + (p.images?.length || 0), 0), [posts]);

  const status = serverBase !== null && serverBase !== undefined
    ? { dot: "bg-emerald-500", label: "Connected" }
    : relay ? { dot: "bg-amber-500", label: "Relay mode" }
      : serverBase === undefined ? { dot: "bg-gray-400 animate-pulse", label: "Probing backend…" }
        : { dot: "bg-rose-500", label: "No backend connected" };

  const viewMeta = VIEW_META[view];

  function applySettings() {
    // The relay is not applied here: the Settings wizard tests and
    // saves it separately (onTestRelay), so an untested URL can never
    // land in storage from this button.
    applyBackend(serverDraft);
    setShowSettings(false);
  }

  function removeRelay() {
    applyRelay("");
    setRelayDraft("");
  }

  return (
    <div className="min-h-screen flex flex-col">
      <main className="flex-1 px-4 sm:px-8 pt-6 pb-4 max-w-6xl w-full mx-auto space-y-6">
        <section className="neu p-4 sm:p-7 space-y-4">
          {/* Branding + controls live inside the card; header stays empty. */}
          <div className="flex items-center gap-3">
            <div className="neu-sm grid place-items-center w-10 h-10 sm:w-12 sm:h-12 shrink-0">
              <svg viewBox="0 0 64 64" className="w-6 h-6 sm:w-7 sm:h-7" aria-hidden>
                <path d="M16 46V18l16 15 16-15v28" fill="none" stroke="#3b82f6"
                  strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </div>
            <div className="min-w-0 flex-1">
              <h1 className="font-brand text-xl sm:text-2xl font-bold tracking-tight">Maages</h1>
              <p className="text-xs text-muted">every image · one ZIP · no login</p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <span className={`w-3 h-3 rounded-full ${status.dot}`}
                title={status.label} aria-label={status.label} role="status" />
              <button className="neu-btn w-8 h-8 grid place-items-center" onClick={() => setShowSettings(true)} aria-label="Settings">
                <FiSettings className="w-4 h-4" />
              </button>
              <button className="neu-btn w-8 h-8 grid place-items-center" onClick={() => setDark(!dark)} aria-label="Toggle theme">
                {dark ? <FiSun className="w-4 h-4" /> : <FiMoon className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <div className="relative">
            <textarea
              className="neu-inset no-scrollbar w-full min-h-28 sm:min-h-32 p-4 pr-10 text-sm outline-none resize-y placeholder:text-[color:var(--muted)] bg-transparent"
              placeholder={"Paste post URLs — one per line\n\nhttps://www.facebook.com/…\nhttps://www.threads.com/share/…\nhttps://www.instagram.com/p/…\nhttps://www.pinterest.com/pin/…"}
              value={urlsText}
              onChange={(e) => setUrlsText(e.target.value)}
            />
            {urlsText && (
              <button className="absolute top-2 right-2 w-7 h-7 grid place-items-center rounded-lg text-muted hover:text-rose-400"
                onClick={() => setUrlsText("")} aria-label="Clear all URLs" title="Clear all URLs">
                <FiX className="w-4 h-4" />
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex gap-1.5">
              {SOURCES.map((s) => (
                <button key={s.label}
                  className={`neu-btn px-2.5 py-2 sm:px-3.5 text-xs font-medium flex items-center gap-1.5 ${source === s.key ? "text-accent" : ""}`}
                  aria-pressed={source === s.key} aria-label={s.label}
                  onClick={() => setSource(s.key)}>
                  <s.icon className="w-3.5 h-3.5" />
                  <span className="hidden sm:inline">{s.label}</span>
                </button>
              ))}
            </div>
            <div className="ml-auto flex gap-2">
              <button className="neu-btn px-3 py-1.5 sm:px-4 sm:py-2.5 text-xs font-semibold flex items-center gap-2"
                onClick={extraction.doFetch} disabled={!!busy} aria-label="Fetch">
                {busy ? <FiRefreshCw className="animate-spin w-4 h-4" /> : <FiDownloadCloud className="w-4 h-4" />}
                <span className="hidden sm:inline">{busy || "Fetch"}</span>
              </button>
              <button className="neu-btn px-3 py-1.5 sm:px-4 sm:py-2.5 text-xs font-semibold flex items-center gap-2 text-accent"
                onClick={() => doZip()} disabled={!!busy || !validCount}
                aria-label={`ZIP${imageTotal ? ` (${imageTotal})` : ""}`}>
                <FiPackage className="w-4 h-4" />
                <span className="hidden sm:inline">ZIP {imageTotal ? `(${imageTotal})` : ""}</span>
              </button>
            </div>
          </div>

          {prog && <ProgressSection prog={prog} />}

          {/* Bottom row inside the card: validity left, history right. */}
          <div className="flex items-center justify-between gap-3">
            <div className="text-xs flex flex-wrap gap-x-3 gap-y-1 min-w-0">
              {urls.length > 0 && (
                <>
                  <span className="text-muted">{validCount}/{urls.length} URL{urls.length > 1 ? "s" : ""} valid</span>
                  {invalid.map((c) => (
                    <span key={c.url} className="text-rose-400 break-all">✕ {c.url} — {c.reason}</span>
                  ))}
                </>
              )}
            </div>
            {/* View switcher sits immediately left of History, inside the card. */}
            <div className="flex items-center gap-3 shrink-0 ml-auto">
              <button className="flex items-center gap-1.5 text-[11px] text-muted hover:text-accent transition"
                onClick={cycleView} title="Switch result display style"
                aria-label={`Result view: ${viewMeta.label}. Click to switch.`}>
                <viewMeta.icon className="w-3.5 h-3.5" />
                {viewMeta.label}
              </button>
              <button className="flex items-center gap-1.5 text-[11px] text-muted hover:text-accent transition"
                onClick={() => setShowHistory(true)} aria-label="Open URL history">
                <FiClock className="w-3.5 h-3.5" />
                History{history.count > 0 ? ` (${history.count})` : ""}
              </button>
            </div>
          </div>
        </section>

        {serverBase === null && !relay && (
          <section className="neu p-5 sm:p-6 flex gap-4 items-start">
            <FiAlertCircle className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
            <div className="text-sm space-y-2">
              <p className="font-semibold">No backend connected</p>
              <p className="text-muted">
                Browsers can't read Facebook/Threads/Instagram/Pinterest responses directly (CORS),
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
              <PostCard key={p.sourceUrl + i} post={p} engine={engine} onZipOne={doZip} busy={!!busy} view={view} />
            ))}
          </section>
        )}
      </main>

      <footer className="px-4 py-6 text-center text-xs text-muted flex items-center justify-center gap-1.5 flex-wrap">
        <span className="font-brand font-semibold">Maages</span>
        <span>v0.8.0</span>
        <span>·</span>
        <FaCopyright className="w-3 h-3" />
        <span>{new Date().getFullYear()} made by</span>
        <a href="https://github.com/motebaya" className="inline-flex items-center gap-1 text-accent font-semibold hover:underline" rel="noreferrer">
          <FiGithub className="w-3 h-3" /> motebaya
        </a>
      </footer>

      {showHistory && (
        <HistoryModal onClose={() => setShowHistory(false)}
          onCleared={history.cleared} />
      )}

      {showSettings && (
        <SettingsModal
          serverDraft={serverDraft} relayDraft={relayDraft} savedRelay={relay}
          onServerChange={setServerDraft} onRelayChange={setRelayDraft}
          onClose={() => setShowSettings(false)} onApply={applySettings}
          onTestRelay={verifyRelay} onRemoveRelay={removeRelay} />
      )}
    </div>
  );
}
