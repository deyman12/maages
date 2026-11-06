// Extraction workflow: one parse request per URL so progress reflects
// real per-URL outcomes, with per-platform counters.

import { useState } from "react";
import { createEngine } from "../../services/engine";
import { errorMessage } from "../../lib/errors";
import { classifyUrl } from "../../services/validate";
import type { UrlClassification } from "../../services/validate";
import type { PlatProgress, Platform, Post, ProgressState } from "../../types/types";

export interface ExtractionDeps {
  source: Platform | null;
  classified: UrlClassification[];
  validUrls: string[];
  validCount: number;
  relay: string;
  refreshConnection: () => Promise<string | null>;
  recordHistory: (urls: string[]) => void;
  setError: (msg: string) => void;
  setBusy: (msg: string) => void;
}

export function useExtraction(deps: ExtractionDeps) {
  const [posts, setPosts] = useState<Post[]>([]);
  const [prog, setProg] = useState<ProgressState | null>(null);

  async function doFetch() {
    const { source, classified, validUrls, validCount, relay,
      refreshConnection, recordHistory, setError, setBusy } = deps;
    if (!validCount) {
      setError(validUrls.length ? "None of the pasted URLs are valid post links."
        : "Paste at least one post URL.");
      return;
    }
    setError(""); setBusy("Fetching posts…");
    recordHistory(validUrls);

    const perPlat: Partial<Record<Platform, PlatProgress>> = {};
    for (const c of classified) {
      if (c.valid && c.platform) {
        const st = perPlat[c.platform] || (perPlat[c.platform] = { total: 0, ok: 0, failed: 0 });
        st.total += 1;
      }
    }
    setProg({
      phase: "running", total: validCount, done: 0, failed: 0, images: 0,
      startedAt: Date.now(), finishedAt: null, current: null, perPlat,
    });

    const bump = (platform: Platform | null, ok: boolean, imgs: number) =>
      setProg((p) => {
        if (!p) return p;
        const pp = { ...p.perPlat };
        if (platform && pp[platform]) {
          pp[platform] = { ...pp[platform],
            ok: pp[platform].ok + (ok ? 1 : 0),
            failed: pp[platform].failed + (ok ? 0 : 1) };
        }
        return { ...p, done: p.done + 1, failed: p.failed + (ok ? 0 : 1),
          images: p.images + imgs, perPlat: pp, current: null };
      });

    const collected: Post[] = [];
    try {
      const found = await refreshConnection();
      const active = createEngine({ serverBase: found ?? null, relay });
      // One request per URL so the progress section gets real per-URL events.
      for (const url of validUrls) {
        const plat = classifyUrl(url, source).platform;
        setProg((p) => (p ? { ...p, current: { url, platform: plat } } : p));
        try {
          const { posts: result } = await active.parse([url], source);
          const p0 = result[0];
          const ok = !!p0 && !p0.error;
          collected.push(...result);
          bump(plat, ok, p0?.images?.length || 0);
        } catch {
          bump(plat, false, 0);
        }
      }
      setPosts(collected);
      if (collected.length && collected.every((p) => p.error)) {
        setError("None of the posts could be parsed — see cards below.");
      }
      setProg((p) => (p ? { ...p, phase: "done", finishedAt: Date.now(), current: null } : p));
    } catch (err: unknown) {
      setError(errorMessage(err));
      setProg(null);
    } finally { setBusy(""); }
  }

  return { posts, prog, doFetch };
}
