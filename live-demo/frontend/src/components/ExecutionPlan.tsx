import { motion } from "framer-motion";
import type { Plan } from "../lib/types";

export default function ExecutionPlan({ plan }: { plan: Plan }) {
  const stepById = new Map(plan.steps.map((s) => [s.step_number, s]));
  const phases: number[][] =
    plan.parallel_groups.length > 0 ? plan.parallel_groups : plan.steps.map((s) => [s.step_number]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
      className="glass-panel rounded-2xl p-6"
    >
      <div className="mb-5 flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-white/50">Execution Plan</h3>
        <span className="mono text-xs text-white/40">~{plan.estimated_latency_ms}ms estimated</span>
      </div>

      <div className="flex flex-wrap items-start gap-3 overflow-x-auto pb-2">
        {phases.map((group, gi) => (
          <div key={gi} className="flex items-center gap-3">
            <div className="flex flex-col gap-2">
              {group.map((stepNum, si) => {
                const step = stepById.get(stepNum);
                if (!step) return null;
                return (
                  <motion.div
                    key={stepNum}
                    initial={{ opacity: 0, x: -14 }}
                    animate={{ opacity: 1, x: 0 }}
                    transition={{ duration: 0.4, delay: gi * 0.25 + si * 0.08 }}
                    className="flex min-w-[190px] items-center gap-2 rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2"
                  >
                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-violet-500/20 text-[11px] font-semibold text-violet-300 light:text-violet-800">
                      {stepNum}
                    </span>
                    <span className="mono text-xs text-white/85">{step.tool_id}</span>
                    {step.repeat_count > 1 && (
                      <span className="mono ml-auto text-[10px] text-cyan-300 light:text-cyan-700">×{step.repeat_count}</span>
                    )}
                  </motion.div>
                );
              })}
              {group.length > 1 && (
                <span className="pl-1 text-[10px] uppercase tracking-wide text-cyan-300/70 light:text-cyan-700">runs in parallel</span>
              )}
            </div>

            {gi < phases.length - 1 && (
              <motion.span
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: gi * 0.25 + 0.18 }}
                className="mt-3 text-lg text-white/25"
              >
                →
              </motion.span>
            )}
          </div>
        ))}
      </div>
    </motion.div>
  );
}
