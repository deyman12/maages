// URL history persisted in localStorage: deduped entries with timestamps,
// CSV export, one-click clear.

export interface HistoryEntry {
  url: string;
  ts: number;
}

const HISTORY_KEY = "mi.history";
const MAX_ENTRIES = 500;

function isEntry(e: unknown): e is HistoryEntry {
  return typeof e === "object" && e !== null &&
    typeof (e as HistoryEntry).url === "string" &&
    typeof (e as HistoryEntry).ts === "number";
}

export function listHistory(): HistoryEntry[] {
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(HISTORY_KEY) || "[]");
    return Array.isArray(raw) ? raw.filter(isEntry) : [];
  } catch {
    return [];
  }
}

export function addHistory(urls: string[]): HistoryEntry[] {
  const existing = listHistory();
  const seen = new Set(existing.map((e) => e.url));
  const now = Date.now();
  const fresh: HistoryEntry[] = [];
  for (const url of urls) {
    if (!seen.has(url)) {
      seen.add(url);
      fresh.push({ url, ts: now });
    }
  }
  const next = [...fresh, ...existing].slice(0, MAX_ENTRIES);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
  return next;
}

export function clearHistory(): void {
  localStorage.removeItem(HISTORY_KEY);
}

function csvCell(text: string): string {
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function historyCsv(entries: HistoryEntry[]): string {
  const rows = ["url,datetime,platform"];
  for (const e of entries) {
    const host = e.url.replace(/^https?:\/\//, "").split("/")[0].replace(/^www\./, "");
    rows.push([csvCell(e.url), new Date(e.ts).toISOString(), csvCell(host)].join(","));
  }
  return rows.join("\r\n") + "\r\n";
}

export function historyCsvName(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  const stamp = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}` +
    `_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
  return `maages_download_history_${stamp}.csv`;
}
