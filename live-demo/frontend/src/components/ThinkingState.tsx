import { motion } from "framer-motion";

export default function ThinkingState() {
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2 text-sm text-white/50">
        <motion.span
          className="h-2 w-2 rounded-full bg-violet-400"
          animate={{ opacity: [0.3, 1, 0.3] }}
          transition={{ duration: 1.1, repeat: Infinity }}
        />
        Analyzing query, ranking candidates, building plan…
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.1, duration: 0.4 }}
            className="glass-panel flex h-36 flex-col justify-between rounded-2xl p-5"
          >
            <div className="flex flex-col gap-2">
              <motion.div
                className="h-4 w-2/3 rounded bg-white/10"
                animate={{ opacity: [0.4, 0.8, 0.4] }}
                transition={{ duration: 1.3, repeat: Infinity, delay: i * 0.15 }}
              />
              <motion.div
                className="h-3 w-1/3 rounded bg-white/5"
                animate={{ opacity: [0.4, 0.8, 0.4] }}
                transition={{ duration: 1.3, repeat: Infinity, delay: i * 0.15 + 0.1 }}
              />
            </div>
            <motion.div
              className="h-1.5 w-full rounded-full bg-white/5"
              animate={{ opacity: [0.4, 0.8, 0.4] }}
              transition={{ duration: 1.3, repeat: Infinity, delay: i * 0.15 + 0.2 }}
            />
          </motion.div>
        ))}
      </div>
    </div>
  );
}
