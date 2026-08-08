import { motion } from "framer-motion";

const EXAMPLES = [
  "pull last quarter's revenue and email the chart to finance@corp.com",
  "restart the payments-api service in production",
  "file a Jira bug and DM my manager",
  "what's the capital of France",
  "Send it to the team.",
];

interface QueryBoxProps {
  value: string;
  onChange: (v: string) => void;
  onSubmit: (query: string) => void;
  loading: boolean;
}

export default function QueryBox({ value, onChange, onSubmit, loading }: QueryBoxProps) {
  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!value.trim() || loading) return;
    onSubmit(value);
  }

  function handleChip(example: string) {
    onChange(example);
    onSubmit(example);
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, delay: 0.15 }}
      className="flex flex-col gap-4"
    >
      <form onSubmit={handleSubmit} className="glass-panel flex flex-col gap-3 rounded-2xl p-3 sm:flex-row sm:items-center">
        <input
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder="Ask for anything an enterprise tool could do…"
          className="flex-1 rounded-xl bg-transparent px-4 py-3 text-base text-white placeholder-white/30 outline-none"
        />
        <motion.button
          type="submit"
          disabled={loading || !value.trim()}
          whileTap={{ scale: 0.96 }}
          whileHover={{ scale: loading ? 1 : 1.02 }}
          className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-500 to-cyan-400 px-6 py-3 text-sm font-semibold text-black transition disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? (
            <>
              <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-black/30 border-t-black" />
              Routing…
            </>
          ) : (
            "Route it"
          )}
        </motion.button>
      </form>

      <div className="flex flex-wrap gap-2">
        {EXAMPLES.map((example, i) => (
          <motion.button
            key={example}
            type="button"
            onClick={() => handleChip(example)}
            disabled={loading}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.3 + i * 0.06 }}
            whileHover={{ y: -1, borderColor: "rgba(255,255,255,0.25)" }}
            whileTap={{ scale: 0.97 }}
            className="rounded-full border border-white/10 bg-white/[0.03] px-3.5 py-1.5 text-xs text-white/55 transition disabled:cursor-not-allowed disabled:opacity-40"
          >
            {example}
          </motion.button>
        ))}
      </div>
    </motion.div>
  );
}
