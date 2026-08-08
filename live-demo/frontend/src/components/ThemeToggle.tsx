import { useEffect, useState } from "react";
import { motion } from "framer-motion";

type Theme = "light" | "dark";

function readInitialTheme(): Theme {
  const attr = document.documentElement.getAttribute("data-theme");
  return attr === "light" ? "light" : "dark";
}

/** Small fixed sun/moon toggle. Mirrors the no-flash bootstrap in index.html:
 *  it reads whatever theme was already applied to <html> and only writes
 *  back on user interaction, so it never fights the initial paint. */
export default function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(readInitialTheme);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("itr-theme", theme);
    } catch {
      // best-effort only — theme still applies for this session
    }
  }, [theme]);

  const isLight = theme === "light";

  return (
    <motion.button
      type="button"
      onClick={() => setTheme(isLight ? "dark" : "light")}
      whileTap={{ scale: 0.92 }}
      aria-label={isLight ? "Switch to dark theme" : "Switch to light theme"}
      title={isLight ? "Switch to dark theme" : "Switch to light theme"}
      className="glass-panel fixed right-4 top-4 z-50 flex h-9 w-9 items-center justify-center rounded-full text-white/70 shadow-lg transition hover:text-white sm:right-6 sm:top-6"
    >
      <motion.span
        key={theme}
        initial={{ opacity: 0, rotate: -60, scale: 0.6 }}
        animate={{ opacity: 1, rotate: 0, scale: 1 }}
        transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
        className="text-base leading-none"
      >
        {isLight ? "🌙" : "☀️"}
      </motion.span>
    </motion.button>
  );
}
