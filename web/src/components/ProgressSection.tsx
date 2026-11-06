import { useEffect, useState } from "react";
import {
  FiCheck, FiX, FiImage, FiActivity, FiCheckCircle, FiAlertCircle,
} from "react-icons/fi";
import { SiFacebook, SiThreads, SiInstagram, SiPinterest } from "react-icons/si";
import type { IconType } from "react-icons";
import type { Platform, ProgressState } from "../types/types";

const PLAT_ICON: Record<Platform, IconType> = {
  facebook: SiFacebook, threads: SiThreads, instagram: SiInstagram,
  pinterest: SiPinterest,
};
const PLATS: Platform[] = ["facebook", "threads", "instagram", "pinterest"];

function fmtTime(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
}

// Concept B — horizontal progress section.
// Elapsed/ETA tick only while phase === "running"; on completion both are
// frozen (finishedAt) and the section shows a terminal completed state.
export default function ProgressSection({ prog }: { prog: ProgressState }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (prog.phase !== "running") return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [prog.phase]);

  const elapsedMs = (prog.finishedAt ?? now) - prog.startedAt;
  const ok = prog.done - prog.failed;
  const pct = prog.total ? Math.round((prog.done / prog.total) * 100) : 0;
  const running = prog.phase === "running";
  const rate = elapsedMs > 500 && prog.done > 0
    ? (prog.done / (elapsedMs / 1000)).toFixed(1) : null;
  const etaMs = running && prog.done > 0 && prog.done < prog.total
    ? (elapsedMs / prog.done) * (prog.total - prog.done) : null;

  return (
    <div className="neu-inset-sm p-4 space-y-3">
      <div className="flex items-baseline justify-between text-xs gap-3">
        <span>
          <b className="text-sm tabular-nums">{pct}%</b>{" "}
          <span className="text-muted">
            {running ? `processing ${prog.done}/${prog.total}` : `processed ${prog.total}/${prog.total}`}
          </span>
        </span>
        {running ? (
          <span className="text-muted tabular-nums">
            elapsed <b className="text-[color:var(--text)]">{fmtTime(elapsedMs)}</b>
            {" · "}ETA <b className="text-[color:var(--text)]">{etaMs != null ? fmtTime(etaMs) : "–"}</b>
          </span>
        ) : (
          <span className="text-muted tabular-nums">finished in <b className="text-[color:var(--text)]">{fmtTime(elapsedMs)}</b></span>
        )}
      </div>

      <div className="h-3 rounded-full overflow-hidden flex" style={{ boxShadow: "var(--shadow-in-sm)" }}>
        <div className="bg-emerald-500 transition-all duration-200" style={{ width: `${(ok / (prog.total || 1)) * 100}%` }} />
        <div className="bg-rose-500 transition-all duration-200" style={{ width: `${(prog.failed / (prog.total || 1)) * 100}%` }} />
        {running && (
          <div className="progress-inflight transition-all duration-150"
            style={{ width: `${(1 / (prog.total || 1)) * 100}%` }} />
        )}
      </div>

      <div className="flex flex-wrap gap-1.5 text-[11px] tabular-nums">
        <span className="neu-inset-sm px-2 py-1 flex items-center gap-1.5">
          <FiCheck className="w-3 h-3 text-emerald-500" /> {ok} ok
        </span>
        <span className={`neu-inset-sm px-2 py-1 flex items-center gap-1.5 ${prog.failed ? "text-rose-400" : "text-muted"}`}>
          <FiX className="w-3 h-3" /> {prog.failed} failed
        </span>
        <span className="neu-inset-sm px-2 py-1 flex items-center gap-1.5">
          <FiImage className="w-3 h-3 text-accent" /> {prog.images} images
        </span>
        {rate && (
          <span className="neu-inset-sm px-2 py-1 flex items-center gap-1.5">
            <FiActivity className="w-3 h-3 text-accent" /> {rate}/s
          </span>
        )}
      </div>

      <div className="space-y-1.5">
        {PLATS.map((p) => {
          const st = prog.perPlat[p];
          if (!st || !st.total) return null;
          const Icon = PLAT_ICON[p];
          const frac = (st.ok + st.failed) / st.total;
          return (
            <div key={p} className="grid grid-cols-[18px_1fr_auto] items-center gap-2.5 text-[11px]">
              <Icon className="w-3.5 h-3.5 text-accent justify-self-center" aria-label={p} />
              <div className="h-1.5 rounded-full overflow-hidden" style={{ boxShadow: "var(--shadow-in-sm)" }}>
                <div className="h-full bg-emerald-500 transition-all duration-200" style={{ width: `${frac * 100}%` }} />
              </div>
              <span className="text-muted tabular-nums">
                {st.ok + st.failed}/{st.total}
                {st.failed > 0 && <span className="text-rose-400"> · {st.failed} failed</span>}
              </span>
            </div>
          );
        })}
      </div>

      {running ? (
        <p className="flex items-center gap-2 text-[11px] text-muted min-w-0">
          <span className="w-2 h-2 rounded-full bg-[color:var(--accent)] animate-pulse shrink-0" />
          <span className="truncate">
            {prog.current
              ? <>processing <b className="text-[color:var(--text)]">{prog.current.platform}</b> · {prog.current.url}</>
              : "starting…"}
          </span>
        </p>
      ) : (
        <p className={`flex items-center gap-2 text-xs font-medium ${prog.failed ? "text-amber-500" : "text-emerald-500"}`}>
          {prog.failed ? <FiAlertCircle className="w-4 h-4 shrink-0" /> : <FiCheckCircle className="w-4 h-4 shrink-0" />}
          Finished {prog.total} URL{prog.total === 1 ? "" : "s"} — {ok} ok
          {prog.failed > 0 && <> · {prog.failed} failed</>}
          {prog.images > 0 && <> · {prog.images} images found</>}
        </p>
      )}
    </div>
  );
}
