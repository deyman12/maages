import { useMemo, useState } from "react";
import { FiClock, FiCopy, FiCheck, FiDownload, FiTrash2, FiX } from "react-icons/fi";
import {
  listHistory, clearHistory, historyCsv, historyCsvName, type HistoryEntry,
} from "./history";
import { saveBlob } from "../downloads/zip";

interface Props {
  onClose: () => void;
  onCleared: () => void;
}

function stamp(ts: number): string {
  const d = new Date(ts);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ` +
    `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export default function HistoryModal({ onClose, onCleared }: Props) {
  const [entries, setEntries] = useState<HistoryEntry[]>(() => listHistory());
  const [copied, setCopied] = useState<string | null>(null);

  const sorted = useMemo(
    () => [...entries].sort((a, b) => b.ts - a.ts),
    [entries]);

  async function copy(url: string) {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(url);
      setTimeout(() => setCopied((c) => (c === url ? null : c)), 1500);
    } catch { /* clipboard unavailable (http) */ }
  }

  function exportCsv() {
    const blob = new Blob(["" + historyCsv(sorted)], { type: "text/csv;charset=utf-8" });
    saveBlob(blob, historyCsvName());
  }

  function clearAll() {
    clearHistory();
    setEntries([]);
    onCleared();
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" onClick={onClose}>
      <div className="neu w-full max-w-lg flex flex-col max-h-[80vh]" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 px-5 pt-5 pb-3">
          <FiClock className="text-accent shrink-0" />
          <h2 className="font-bold text-sm flex-1">
            URL history
            <span className="ml-2 text-xs font-medium text-muted neu-inset-sm px-2 py-0.5">
              {entries.length} URL{entries.length === 1 ? "" : "s"}
            </span>
          </h2>
          <button className="neu-btn w-8 h-8 grid place-items-center shrink-0"
            onClick={onClose} aria-label="Close history"><FiX className="w-4 h-4" /></button>
        </div>

        {entries.length === 0 ? (
          <p className="text-sm text-muted px-5 pb-6">No URLs stored yet — fetched and packed links appear here automatically.</p>
        ) : (
          <ul className="flex-1 overflow-y-auto px-5 space-y-2 pb-3">
            {sorted.map((e) => (
              <li key={e.url + e.ts}
                className="neu-inset-sm p-3 flex items-start gap-3 cursor-pointer"
                onClick={() => copy(e.url)} title="Click to copy">
                <div className="min-w-0 flex-1">
                  <p className="text-xs break-all leading-snug">{e.url}</p>
                  <p className="text-[10px] text-muted mt-1">{stamp(e.ts)}</p>
                </div>
                <span className="shrink-0 text-accent mt-0.5">
                  {copied === e.url ? <FiCheck className="w-4 h-4" /> : <FiCopy className="w-4 h-4" />}
                </span>
              </li>
            ))}
          </ul>
        )}

        {entries.length > 0 && (
          <div className="flex justify-end gap-2 px-5 pb-5 pt-1">
            <button className="neu-btn px-3 py-2 text-xs flex items-center gap-2 text-rose-400"
              onClick={clearAll}>
              <FiTrash2 className="w-3.5 h-3.5" /> Clear
            </button>
            <button className="neu-btn px-3 py-2 text-xs flex items-center gap-2 text-accent font-semibold"
              onClick={exportCsv}>
              <FiDownload className="w-3.5 h-3.5" /> Export CSV
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
