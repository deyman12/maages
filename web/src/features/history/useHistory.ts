// History badge count + recording, backed by the localStorage store.

import { useCallback, useState } from "react";
import { addHistory, listHistory } from "./history";

export function useHistory(): {
  count: number;
  record: (urls: string[]) => void;
  cleared: () => void;
} {
  const [count, setCount] = useState(() => listHistory().length);
  const record = useCallback((urls: string[]) => {
    addHistory(urls);
    setCount(listHistory().length);
  }, []);
  const cleared = useCallback(() => setCount(0), []);
  return { count, record, cleared };
}
