// Result display style: carousel -> compact -> list -> grid, persisted.

import { useEffect, useState } from "react";
import type { ViewStyle } from "../types/types";
import { VIEW_ORDER, loadViewStyle } from "../types/types";

export function useViewStyle(): { view: ViewStyle; cycleView: () => void } {
  const [view, setView] = useState<ViewStyle>(loadViewStyle);
  useEffect(() => { localStorage.setItem("mi.viewStyle", view); }, [view]);
  const cycleView = () =>
    setView((v) => VIEW_ORDER[(VIEW_ORDER.indexOf(v) + 1) % VIEW_ORDER.length]);
  return { view, cycleView };
}
