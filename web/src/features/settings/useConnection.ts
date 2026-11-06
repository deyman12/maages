// Backend connection state: server probe, relay template, engine wiring.

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  connectServer, createEngine, findServer, getRelay, probeServer, setRelay,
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

  return { serverBase, relay, engine, refreshConnection, applyBackend, applyRelay };
}
