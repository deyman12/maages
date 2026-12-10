// Backend connection state: server probe, relay template, engine wiring.

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  connectServer, createEngine, findServer, getRelay, normalizeRelayTemplate,
  probeRelay, probeServer, setRelay,
} from "../../services/engine";

export function useConnection() {
  // undefined = probing, null = no server found
  const [serverBase, setServerBase] = useState<string | null | undefined>(undefined);
  const [relay, setRelayTpl] = useState(() => getRelay());

  const refreshConnection = useCallback(async () => {
    const found = await findServer();
    setServerBase(found);
    return found;
  }, []);

  useEffect(() => { refreshConnection(); }, [refreshConnection]);

  const engine = useMemo(
    () => createEngine({ serverBase: serverBase ?? null, relay }),
    [serverBase, relay]);

  // Settings apply: an empty base restores auto-detection.
  function applyBackend(base: string) {
    const trimmed = base.trim().replace(/\/+$/, "");
    if (trimmed) {
      connectServer(trimmed);
      probeServer(trimmed).then((ok) => setServerBase(ok ? trimmed : null));
    } else {
      connectServer(null);
      refreshConnection();
    }
  }

  function applyRelay(tpl: string) {
    setRelay(tpl);
    setRelayTpl(tpl);
  }

  // Settings wizard, step 3: normalize the pasted URL into template
  // form, probe the relay, and persist only when the probe succeeds —
  // a failed test leaves the previously saved relay untouched.
  async function verifyRelay(draft: string) {
    const template = normalizeRelayTemplate(draft);
    if (!template) return { ok: false, template };
    const ok = await probeRelay(template);
    if (ok) applyRelay(template);
    return { ok, template };
  }

  return {
    serverBase, relay, engine, refreshConnection, applyBackend, applyRelay,
    verifyRelay,
  };
}
