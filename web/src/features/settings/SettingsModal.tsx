// Backend settings dialog: the server draft is owned by the caller and
// applied via onApply. The relay section is a guided setup — its
// test & save goes through onTestRelay, which persists only when the
// relay probe succeeds.

import { useState } from "react";
import { FiServer } from "react-icons/fi";

// One-click deploy of web/worker: Cloudflare reads the Wrangler config
// from that subdirectory, so the button deploys just the relay worker.
const RELAY_DEPLOY_URL = "https://deploy.workers.cloudflare.com/?url="
  + encodeURIComponent("https://github.com/motebaya/maages/tree/main/web/worker");

type RelayStatus = "idle" | "testing" | "ok" | "error";

function StepBadge({ n }: { n: number }) {
  return (
    <span className="neu-sm w-5 h-5 grid place-items-center text-[11px] font-bold shrink-0">
      {n}
    </span>
  );
}

export default function SettingsModal({
  serverDraft, relayDraft, savedRelay, onServerChange, onRelayChange,
  onClose, onApply, onTestRelay, onRemoveRelay,
}: {
  serverDraft: string;
  relayDraft: string;
  savedRelay: string;
  onServerChange: (v: string) => void;
  onRelayChange: (v: string) => void;
  onClose: () => void;
  onApply: () => void;
  onTestRelay: (draft: string) => Promise<{ ok: boolean; template: string }>;
  onRemoveRelay: () => void;
}) {
  const [relayStatus, setRelayStatus] = useState<RelayStatus>("idle");

  function editRelay(v: string) {
    setRelayStatus("idle");
    onRelayChange(v);
  }

  async function testRelay() {
    setRelayStatus("testing");
    const { ok, template } = await onTestRelay(relayDraft);
    if (ok) onRelayChange(template);
    setRelayStatus(ok ? "ok" : "error");
  }

  function removeRelay() {
    setRelayStatus("idle");
    onRemoveRelay();
  }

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

        <div className="space-y-3 pt-1">
          <p className="text-xs font-semibold">Personal relay — guided setup</p>

          <div className="flex gap-2.5">
            <StepBadge n={1} />
            <div className="text-xs text-muted space-y-1.5">
              <p>Deploy the tiny relay worker on Cloudflare (free, no terminal needed):</p>
              <a className="neu-btn px-3 py-1.5 inline-block text-accent font-semibold"
                href={RELAY_DEPLOY_URL} target="_blank" rel="noreferrer">
                Deploy to Cloudflare
              </a>
            </div>
          </div>

          <div className="flex gap-2.5">
            <StepBadge n={2} />
            <label className="block flex-1 text-xs text-muted space-y-1.5">
              Paste your worker URL — the {'{url}'} template part is added for you
              <input className="neu-inset-sm w-full p-3 text-sm outline-none bg-transparent"
                placeholder="https://maages-relay.your-name.workers.dev"
                value={relayDraft} onChange={(e) => editRelay(e.target.value)} />
            </label>
          </div>

          <div className="flex gap-2.5">
            <StepBadge n={3} />
            <div className="text-xs text-muted space-y-1.5">
              <button className="neu-btn px-3 py-1.5 text-accent font-semibold disabled:opacity-50"
                disabled={!relayDraft.trim() || relayStatus === "testing"}
                onClick={testRelay}>
                {relayStatus === "testing" ? "Testing…" : "Test & save relay"}
              </button>
              {relayStatus === "ok" && (
                <p className="text-emerald-500">Relay answered — saved. Relay mode is ready.</p>
              )}
              {relayStatus === "error" && (
                <p className="text-rose-500">
                  That URL didn't answer as a relay — check the address and try
                  again. Nothing was saved.
                </p>
              )}
              {relayStatus === "idle" && savedRelay && (
                <p>Saved relay: <span className="break-all">{savedRelay}</span></p>
              )}
            </div>
          </div>

          {savedRelay && (
            <button className="text-xs text-muted underline" onClick={removeRelay}>
              Remove saved relay
            </button>
          )}
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <button className="neu-btn px-4 py-2 text-sm" onClick={onClose}>Cancel</button>
          <button className="neu-btn px-4 py-2 text-sm text-accent font-semibold" onClick={onApply}>Apply</button>
        </div>
      </div>
    </div>
  );
}
