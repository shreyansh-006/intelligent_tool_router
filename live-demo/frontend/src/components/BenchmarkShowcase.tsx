import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { runBenchmark } from "../lib/api";
import type { BenchmarkResponse } from "../lib/types";
import CountUp from "./CountUp";

type Status = "idle" | "loading" | "done" | "error";

export default function BenchmarkShowcase() {
  const [status, setStatus] = useState<Status>("idle");
  const [data, setData] = useState<BenchmarkResponse | null>(null);

  async function handleRun() {
    setStatus("loading");
    try {
      const res = await runBenchmark();
      setData(res);
      setStatus("done");
    } catch {
      setStatus("error");
    }
  }

  return (
    <div className="glass-panel rounded-2xl p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-white/50">Internal Benchmark</h3>
          <p className="mt-1 text-sm text-white/40">
            29 scored routing test cases, run live against the active catalog.
          </p>
        </div>
        <motion.button
          whileTap={{ scale: 0.96 }}
          onClick={handleRun}
          disabled={status === "loading"}
          className="rounded-xl bg-gradient-to-r from-violet-500 to-cyan-400 px-5 py-2.5 text-sm font-semibold text-black transition disabled:opacity-60"
        >
          {status === "loading" ? "Running…" : status === "done" ? "Run Again" : "Run Benchmark"}
        </motion.button>
      </div>

      <AnimatePresence mode="wait">
        {status === "loading" && (
          <motion.div
            key="loading"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="mt-6 grid gap-3 sm:grid-cols-4"
          >
            {[0, 1, 2, 3].map((i) => (
              <motion.div
                key={i}
                className="h-16 rounded-xl bg-white/5"
                animate={{ opacity: [0.4, 0.7, 0.4] }}
                transition={{ duration: 1.3, repeat: Infinity, delay: i * 0.15 }}
              />
            ))}
          </motion.div>
        )}

        {status === "error" && (
          <motion.p
            key="error"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="mt-4 text-sm text-red-300 light:text-red-700"
          >
            Benchmark failed to run — check that the router backend is reachable.
          </motion.p>
        )}

        {status === "done" && data && (
          <motion.div
            key="done"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="mt-6 flex flex-col gap-6"
          >
            <div className="flex flex-wrap items-end gap-8">
              <div>
                <div className="accent-gradient-text text-4xl font-extrabold">
                  <CountUp to={data.passed} duration={1} />
                  <span>/</span>
                  <CountUp to={data.cases} duration={1} />
                </div>
                <div className="mt-1 text-[11px] uppercase tracking-wide text-white/40">cases passed</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-cyan-300 light:text-cyan-700">
                  <CountUp to={data.token_savings * 100} decimals={1} suffix="%" duration={1.2} />
                </div>
                <div className="mt-1 text-[11px] uppercase tracking-wide text-white/40">token savings</div>
              </div>
              <div>
                <div className="mono text-2xl font-bold text-white/80">
                  <CountUp to={data.avg_routed_tokens} duration={1.2} />
                  <span className="text-white/30"> / {data.full_catalog_tokens}</span>
                </div>
                <div className="mt-1 text-[11px] uppercase tracking-wide text-white/40">avg routed / full tokens</div>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {Object.entries(data.per_category).map(([name, cat], i) => {
                const pct = cat.total > 0 ? (cat.passed / cat.total) * 100 : 0;
                return (
                  <div key={name}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="capitalize text-white/60">{name.replace(/_/g, " ")}</span>
                      <span className="mono text-white/40">
                        {cat.passed}/{cat.total}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-white/5">
                      <motion.div
                        className={`h-full rounded-full ${pct === 100 ? "bg-emerald-400" : "bg-amber-400"}`}
                        initial={{ width: 0 }}
                        animate={{ width: `${pct}%` }}
                        transition={{ duration: 0.9, delay: i * 0.05, ease: "easeOut" }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
