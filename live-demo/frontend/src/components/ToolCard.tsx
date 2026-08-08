import { motion } from "framer-motion";
import type { SelectedTool } from "../lib/types";
import { clusterStyle } from "../lib/clusterColors";
import CountUp from "./CountUp";

export default function ToolCard({ tool, index }: { tool: SelectedTool; index: number }) {
  const cs = clusterStyle(tool.cluster);
  const isWrite = tool.side_effects?.toLowerCase() === "write";
  const pct = Math.round(tool.confidence * 100);
  const delay = index * 0.12;

  return (
    <motion.div
      initial={{ opacity: 0, y: 24, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.45, delay, ease: [0.16, 1, 0.3, 1] }}
      whileHover={{ y: -3 }}
      className="glass-panel relative flex flex-col gap-4 rounded-2xl p-5 transition-colors hover:border-violet-400/30"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-col gap-2">
          <span className="mono text-[15px] font-semibold leading-tight text-white break-all">{tool.tool_id}</span>
          <div className="flex flex-wrap gap-1.5">
            <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${cs.bg} ${cs.text} ${cs.border}`}>
              {tool.cluster}
            </span>
            <span
              className={
                isWrite
                  ? "rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300 light:text-amber-700"
                  : "rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 text-[11px] font-medium text-sky-300 light:text-sky-700"
              }
            >
              {tool.side_effects || "read"}
            </span>
          </div>
        </div>
        <div className="flex shrink-0 flex-col items-end">
          <span className="text-2xl font-bold text-white">
            <CountUp to={pct} duration={1} delay={delay + 0.15} suffix="%" />
          </span>
          <span className="text-[10px] uppercase tracking-wide text-white/40">confidence</span>
        </div>
      </div>

      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/5">
        <motion.div
          className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 1, delay: delay + 0.15, ease: "easeOut" }}
        />
      </div>

      <p className="text-sm leading-relaxed text-white/70">{tool.selection_reason}</p>

      {tool.alternatives_rejected?.length > 0 && (
        <p className="mono text-[11px] text-white/35">
          rejected: {tool.alternatives_rejected.join(", ")}
        </p>
      )}
    </motion.div>
  );
}
