// ZIP download workflow: packs the current selection (or an explicit
// list), saves the blob, and surfaces partial-failure / cancel results.

import { errorMessage } from "../../lib/errors";
import { saveBlob } from "./zip";
import type { Engine, Platform } from "../../types/types";

export interface DownloadDeps {
  engine: Engine;
  source: Platform | null;
  validUrls: string[];
  recordHistory: (urls: string[]) => void;
  setError: (msg: string) => void;
  setBusy: (msg: string) => void;
}

export function useDownloads(deps: DownloadDeps) {
  async function doZip(list?: string[]) {
    const { engine, source, validUrls, recordHistory, setError, setBusy } = deps;
    setError(""); setBusy("Building ZIP…");
    const targets = list || validUrls;
    recordHistory(targets);
    try {
      const { blob, filename, failed, cancelled } = await engine.zip(targets, source);
      if (cancelled) {
        setError("ZIP cancelled — nothing was saved.");
        return;
      }
      saveBlob(blob, filename);
      if (failed > 0) {
        setError(`ZIP incomplete — ${failed} image(s) could not be fetched.`);
      }
    } catch (err: unknown) {
      setError(errorMessage(err));
    } finally { setBusy(""); }
  }

  return { doZip };
}
