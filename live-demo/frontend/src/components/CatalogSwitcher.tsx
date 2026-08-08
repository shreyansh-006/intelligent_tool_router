import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { getAvailableCatalogs, loadCatalog, getHealth } from "../lib/api";

interface CatalogSwitcherProps {
  onSwitched?: (toolCount: number, name: string) => void;
}

export default function CatalogSwitcher({ onSwitched }: CatalogSwitcherProps) {
  const [available, setAvailable] = useState<string[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [toolCount, setToolCount] = useState<number | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const [unreachable, setUnreachable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getAvailableCatalogs(), getHealth()])
      .then(([cat, health]) => {
        if (cancelled) return;
        setAvailable(cat.available);
        setActive(cat.active);
        setToolCount(health.catalog_tools);
      })
      .catch(() => {
        if (!cancelled) setUnreachable(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleSwitch(name: string) {
    if (name === active || pending) return;
    setPending(name);
    try {
      const res = await loadCatalog(name);
      setActive(res.active);
      setToolCount(res.tool_count);
      onSwitched?.(res.tool_count, res.active);
    } catch {
      setUnreachable(true);
    } finally {
      setPending(null);
    }
  }

  if (unreachable || available.length === 0) {
    return (
      <div className="glass-panel rounded-2xl p-4 text-xs text-white/30">
        Catalog switcher unavailable — connect to the router to hot-swap catalogs.
      </div>
    );
  }

  return (
    <div className="glass-panel flex flex-wrap items-center gap-3 rounded-2xl p-4">
      <span className="text-xs font-medium uppercase tracking-wide text-white/40">Catalog</span>
      <div className="flex flex-wrap gap-2">
        {available.map((name) => (
          <motion.button
            key={name}
            whileTap={{ scale: 0.96 }}
            onClick={() => handleSwitch(name)}
            disabled={pending !== null}
            className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
              active === name
                ? "border-violet-400/50 bg-violet-500/20 text-violet-200 light:text-violet-800"
                : "border-white/10 text-white/50 hover:border-white/25 hover:text-white/80"
            }`}
          >
            {pending === name ? "Loading…" : name}
          </motion.button>
        ))}
      </div>
      <AnimatePresence mode="wait">
        {toolCount != null && (
          <motion.span
            key={toolCount}
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 4 }}
            className="mono ml-auto text-xs text-cyan-300 light:text-cyan-700"
          >
            {toolCount} tools loaded
          </motion.span>
        )}
      </AnimatePresence>
    </div>
  );
}
