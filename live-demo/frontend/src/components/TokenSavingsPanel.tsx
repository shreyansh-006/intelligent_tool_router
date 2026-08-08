import { motion } from "framer-motion";
import CountUp from "./CountUp";
import type { TokenSavings } from "../lib/types";

export default function TokenSavingsPanel({ savings }: { savings: TokenSavings }) {
  const pct =
    savings.full_catalog_tokens > 0
      ? (savings.routed_subset_tokens / savings.full_catalog_tokens) * 100
      : 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay: 0.1 }}
      className="glass-panel rounded-2xl p-6"
    >
      <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-white/50">Token Savings</h3>
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="accent-gradient-text text-4xl font-extrabold">
            <CountUp to={savings.savings_percent} decimals={1} suffix="%" duration={1.3} />
          </div>
          <p className="mt-1 text-sm text-white/50">fewer tokens sent to the LLM, this query</p>
        </div>
        <div className="flex gap-8 text-right">
          <div>
            <div className="mono text-xl font-semibold text-white/80">
              <CountUp to={savings.full_catalog_tokens} duration={1.1} />
            </div>
            <div className="text-[10px] uppercase tracking-wide text-white/40">full catalog</div>
          </div>
          <div>
            <div className="mono text-xl font-semibold text-cyan-300 light:text-cyan-700">
              <CountUp to={savings.routed_subset_tokens} duration={1.1} delay={0.25} />
            </div>
            <div className="text-[10px] uppercase tracking-wide text-white/40">routed subset</div>
          </div>
        </div>
      </div>
      <div className="mt-5 h-3 w-full overflow-hidden rounded-full bg-white/5">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400"
          initial={{ width: "100%" }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 1.3, ease: "easeOut", delay: 0.2 }}
        />
      </div>
    </motion.div>
  );
}
