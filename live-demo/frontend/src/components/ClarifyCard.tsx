import { useState, type FormEvent } from "react";
import { motion } from "framer-motion";

interface ClarifyCardProps {
  question: string;
  originalQuery: string;
  onAnswer: (mergedQuery: string) => void;
}

export default function ClarifyCard({ question, originalQuery, onAnswer }: ClarifyCardProps) {
  const [answer, setAnswer] = useState("");

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!answer.trim()) return;
    onAnswer(`${originalQuery} ${answer.trim()}`);
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="glass-panel rounded-2xl border-amber-500/20 p-6"
    >
      <div className="mb-3 flex items-center gap-2 text-amber-300 light:text-amber-700">
        <span className="flex h-6 w-6 items-center justify-center rounded-full bg-amber-500/15 text-sm">?</span>
        <h3 className="text-sm font-semibold uppercase tracking-wide">Needs clarification</h3>
      </div>
      <p className="text-white/80">{question}</p>
      <form onSubmit={handleSubmit} className="mt-4 flex flex-col gap-3 sm:flex-row">
        <input
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          placeholder="Answer the question above…"
          autoFocus
          className="flex-1 rounded-xl border border-white/10 bg-white/5 px-4 py-2.5 text-sm text-white placeholder-white/30 outline-none focus:border-amber-400/50"
        />
        <motion.button
          type="submit"
          whileTap={{ scale: 0.96 }}
          disabled={!answer.trim()}
          className="rounded-xl bg-amber-500/90 px-5 py-2.5 text-sm font-semibold text-black transition hover:bg-amber-400 disabled:opacity-50"
        >
          Re-submit
        </motion.button>
      </form>
    </motion.div>
  );
}
