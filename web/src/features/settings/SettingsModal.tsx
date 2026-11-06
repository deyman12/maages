// Backend settings dialog: presentational only — drafts are owned by
// the caller, applying them goes through onApply.

import { FiServer } from "react-icons/fi";

export default function SettingsModal({
  serverDraft, relayDraft, onServerChange, onRelayChange, onClose, onApply,
}: {
  serverDraft: string;
  relayDraft: string;
  onServerChange: (v: string) => void;
  onRelayChange: (v: string) => void;
  onClose: () => void;
  onApply: () => void;
}) {
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" onClick={onClose}>
      <div className="neu w-full max-w-md p-6 space-y-4" onClick={(e) => e.stopPropagation()}>
        <h2 className="font-bold flex items-center gap-2"><FiServer /> Backend</h2>
        <label className="block text-xs text-muted space-y-1.5">
          Local server URL (leave empty to auto-detect)
          <input className="neu-inset-sm w-full p-3 text-sm outline-none bg-transparent"
            placeholder="http://127.0.0.1:8765"
            value={serverDraft} onChange={(e) => onServerChange(e.target.value)} />
        </label>
        <label className="block text-xs text-muted space-y-1.5">
          Personal relay template (optional, {'{url}'} = encoded target)
          <input className="neu-inset-sm w-full p-3 text-sm outline-none bg-transparent"
            placeholder="https://your-worker.workers.dev/?url={url}"
            value={relayDraft} onChange={(e) => onRelayChange(e.target.value)} />
        </label>
        <div className="flex justify-end gap-2 pt-1">
          <button className="neu-btn px-4 py-2 text-sm" onClick={onClose}>Cancel</button>
          <button className="neu-btn px-4 py-2 text-sm text-accent font-semibold" onClick={onApply}>Apply</button>
        </div>
      </div>
    </div>
  );
}
