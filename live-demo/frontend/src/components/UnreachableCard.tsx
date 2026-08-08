import { motion } from "framer-motion";

interface UnreachableCardProps {
  baseUrl: string;
  onRetry: () => void;
}

export default function UnreachableCard({ baseUrl, onRetry }: UnreachableCardProps) {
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
      <h3 className="text-lg font-semibold text-white">Can&rsquo;t reach the router</h3>
      <p className="max-w-md text-sm text-white/50">
        Can&rsquo;t reach the router at <span className="mono text-white/70">{baseUrl}</span> — is it running?
      </p>
      <pre className="mono mt-2 max-w-full overflow-x-auto rounded-lg bg-black/40 px-4 py-3 text-left text-xs text-white/60">
{`cd live-demo/backend
source venv/bin/activate
uvicorn app.main:app --port 8000`}
      </pre>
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
