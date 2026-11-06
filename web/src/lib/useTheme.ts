// Theme toggle: mirrors the html.dark class and persists the choice.

import { useEffect, useState } from "react";

export function useTheme(): [boolean, (d: boolean) => void] {
  const [dark, setDark] = useState(() =>
    document.documentElement.classList.contains("dark"));
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("mi.theme", dark ? "dark" : "light");
  }, [dark]);
  return [dark, setDark];
}
