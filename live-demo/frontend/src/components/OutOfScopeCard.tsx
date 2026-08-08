import { motion } from "framer-motion";

export default function OutOfScopeCard({ query }: { query: string }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="glass-panel flex flex-col items-center gap-3 rounded-2xl p-10 text-center"
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-full border border-white/10 bg-white/5 text-2xl text-white/50">
        &#8709;
      </div>
      <h3 className="text-lg font-semibold text-white">No tool applies</h3>
      <p className="max-w-md text-sm text-white/50">
        &ldquo;{query}&rdquo; doesn&rsquo;t match any tool in the active catalog. The router
        correctly declined instead of guessing — that&rsquo;s the point.
      </p>
    </motion.div>
  );
}
