import { motion } from "framer-motion";

interface ErrorCardProps {
  message: string;
  onRetry: () => void;
}

/** Generic non-network error state (e.g. a 4xx/5xx from the router). */
export default function ErrorCard({ message, onRetry }: ErrorCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="glass-panel flex flex-col items-center gap-3 rounded-2xl border-red-500/20 p-10 text-center"
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-full border border-red-500/30 bg-red-500/10 text-2xl text-red-300 light:text-red-700">
        !
      </div>
      <h3 className="text-lg font-semibold text-white">Something went wrong</h3>
      <p className="mono max-w-md text-xs text-white/50">{message}</p>
      <motion.button
        whileTap={{ scale: 0.96 }}
        onClick={onRetry}
        className="mt-2 rounded-xl border border-white/15 px-4 py-2 text-sm text-white/80 transition hover:border-white/30 hover:bg-white/5"
      >
        Retry
      </motion.button>
    </motion.div>
  );
}
