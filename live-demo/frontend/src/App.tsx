import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import BackgroundBlobs from "./components/BackgroundBlobs";
import ThemeToggle from "./components/ThemeToggle";
import Hero from "./components/Hero";
import QueryBox from "./components/QueryBox";
import ThinkingState from "./components/ThinkingState";
import ToolCard from "./components/ToolCard";
import ExecutionPlan from "./components/ExecutionPlan";
import TokenSavingsPanel from "./components/TokenSavingsPanel";
import ClarifyCard from "./components/ClarifyCard";
import OutOfScopeCard from "./components/OutOfScopeCard";
import UnreachableCard from "./components/UnreachableCard";
import ErrorCard from "./components/ErrorCard";
import CatalogSwitcher from "./components/CatalogSwitcher";
import BenchmarkShowcase from "./components/BenchmarkShowcase";
import { useRouteQuery } from "./hooks/useRouteQuery";
import { API_BASE_URL } from "./lib/api";

function SectionHeading({ eyebrow, title }: { eyebrow: string; title: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="mono text-[11px] uppercase tracking-[0.2em] text-violet-300/70 light:text-violet-700">{eyebrow}</span>
      <span className="h-px flex-1 bg-white/10" />
      <span className="text-sm text-white/40">{title}</span>
    </div>
  );
}

function App() {
  const [query, setQuery] = useState("");
  const [catalogInfo, setCatalogInfo] = useState<{ name: string; count: number } | null>(null);
  const { status, data, errorMessage, lastQuery, submit } = useRouteQuery();

  function handleSubmit(q: string) {
    setQuery(q);
    submit(q);
  }

  return (
    <div className="relative min-h-screen">
      <BackgroundBlobs />
      <ThemeToggle />

      <main className="relative mx-auto flex max-w-5xl flex-col gap-12 px-6 pb-20">
        <Hero />

        <section className="flex flex-col gap-6">
          <QueryBox value={query} onChange={setQuery} onSubmit={handleSubmit} loading={status === "loading"} />

          <AnimatePresence mode="wait">
            {status === "loading" && (
              <motion.div key="loading" exit={{ opacity: 0 }}>
                <ThinkingState />
              </motion.div>
            )}

            {status === "unreachable" && (
              <UnreachableCard key="unreachable" baseUrl={API_BASE_URL} onRetry={() => submit(lastQuery || query)} />
            )}

            {status === "error" && (
              <ErrorCard
                key="error"
                message={errorMessage ?? "Something went wrong."}
                onRetry={() => submit(lastQuery || query)}
              />
            )}

            {status === "out_of_scope" && data && <OutOfScopeCard key="oos" query={data.query} />}

            {status === "clarify" && data && (
              <ClarifyCard
                key="clarify"
                question={data.clarify_question ?? "Could you clarify your request?"}
                originalQuery={data.query}
                onAnswer={handleSubmit}
              />
            )}

            {status === "result" && data && (
              <motion.div
                key="result"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="flex flex-col gap-8"
              >
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  {data.selected_tools.map((tool, i) => (
                    <ToolCard key={tool.tool_id} tool={tool} index={i} />
                  ))}
                </div>
                <ExecutionPlan plan={data.plan} />
                {data.explanation.token_savings && (
                  <TokenSavingsPanel savings={data.explanation.token_savings} />
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </section>

        <section className="flex flex-col gap-4">
          <SectionHeading eyebrow="Catalog" title="hot-swap the active tool catalog" />
          <CatalogSwitcher onSwitched={(count, name) => setCatalogInfo({ count, name })} />
        </section>

        <section className="flex flex-col gap-4">
          <SectionHeading eyebrow="Benchmark" title="scored routing accuracy, live" />
          <BenchmarkShowcase />
        </section>
      </main>

      <footer className="relative pb-10 text-center text-xs text-white/25">
        Intelligent Tool Router · local live demo · routing against{" "}
        {catalogInfo ? `${catalogInfo.count} tools (${catalogInfo.name})` : "the active catalog"}
      </footer>
    </div>
  );
}

export default App;
