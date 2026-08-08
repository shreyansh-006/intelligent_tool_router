import { motion } from "framer-motion";

export default function Hero() {
  return (
    <section className="relative flex flex-col items-center px-6 pb-10 pt-14 text-center sm:pt-20">
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
        className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/5 px-4 py-1.5 text-xs font-medium tracking-wide text-violet-200/90 light:text-violet-800"
      >
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-emerald-400" />
        </span>
        LIVE ROUTING DEMO
      </motion.div>

      <motion.h1
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.1 }}
        className="max-w-4xl text-4xl font-extrabold tracking-tight sm:text-6xl"
      >
        Intelligent <span className="accent-gradient-text">Tool Router</span>
      </motion.h1>

      <motion.p
        initial={{ opacity: 0, y: 18 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.7, delay: 0.22 }}
        className="mt-6 max-w-2xl text-lg text-white/60 sm:text-xl"
      >
        Filters 60+ enterprise tools down to the 2–3 that matter, per query
        <span className="text-white/90"> — with a plan, not just a list.</span>
      </motion.p>

      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.7, delay: 0.4 }}
        className="mt-7 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-white/35"
      >
        <span>No fine-tuning</span>
        <span className="h-1 w-1 rounded-full bg-white/20" />
        <span>No prompt stuffing</span>
        <span className="h-1 w-1 rounded-full bg-white/20" />
        <span>Deterministic, explainable plans</span>
      </motion.div>
    </section>
  );
}
