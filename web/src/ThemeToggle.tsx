import { useState } from "react";
import { MoonIcon, SunIcon } from "./icons";

/** index.html picks the first theme: the saved one, or whatever the computer uses. */
export function ThemeToggle() {
  const [dark, setDark] = useState(document.documentElement.dataset.theme === "dark");

  function flip() {
    const theme = dark ? "light" : "dark";
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch { /* private window: it still works until the tab closes */ }
    setDark(!dark);
  }

  return (
    <button type="button" className="theme" role="switch" aria-checked={dark} aria-label="Dark mode" title={dark ? "Switch to light mode" : "Switch to dark mode"} onClick={flip}>
      <SunIcon /><MoonIcon />
    </button>
  );
}
