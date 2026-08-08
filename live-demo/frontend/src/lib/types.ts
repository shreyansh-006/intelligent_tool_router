// Types matching the Intelligent Tool Router API contract exactly.
// See backend app/main.py (routes under /api/v1) for the source of truth.

export interface SelectedTool {
  tool_id: string;
  confidence: number;
  cluster: string;
  side_effects: string;
  selection_reason: string;
  alternatives_rejected: string[];
}

export interface PlanStep {
  step_number: number;
  tool_id: string;
  depends_on: number[];
  input_mapping: Record<string, string>;
  repeat_count: number;
  parallel_group: number | null;
}

export interface Plan {
  steps: PlanStep[];
  parallel_groups: number[][];
  estimated_latency_ms: number;
  data_flow_graph: Record<string, number[]>;
  call_plan: string[];
}

export interface RankedCandidate {
  tool_id: string;
  cluster: string;
  confidence: number;
  selected: boolean;
}

export interface TokenSavings {
  full_catalog_tokens: number;
  routed_subset_tokens: number;
  savings_percent: number;
}

export interface Explanation {
  query?: string;
  intent_decomposition: string[];
  clusters_selected: string[];
  candidates_considered: number;
  candidates_after_dedup: number;
  tier: string;
  fallback_triggered: boolean;
  latency_ms: number;
  timeline: string[];
  selected_tools?: unknown[];
  token_savings: TokenSavings | null;
}

export interface RouteResponse {
  query: string;
  selected_tools: SelectedTool[];
  plan: Plan;
  clarify: boolean;
  clarify_question: string | null;
  out_of_scope: boolean;
  llm_calls_made: number;
  ranked_candidates: RankedCandidate[];
  explanation: Explanation;
}

export type RouteFormat = "native" | "openai" | "anthropic" | "mcp" | "langchain";

export interface CatalogAvailable {
  available: string[];
  active: string;
}

export interface CatalogLoadResponse {
  status: string;
  active: string;
  tool_count: number;
}

export interface CatalogTool {
  id: string;
  name: string;
  description: string;
  cluster: string;
}

export interface CatalogListResponse {
  tool_count: number;
  returned: number;
  clusters: string[];
  tools: CatalogTool[];
}

export interface HealthResponse {
  status: string;
  catalog_tools: number;
  embedder_backend: string;
  llm_enabled: boolean;
  active_catalog: string;
}

export interface BenchmarkCategoryResult {
  passed: number;
  total: number;
}

export interface BenchmarkDetail {
  id: string;
  category: string;
  passed: boolean;
  selected: string[];
  reasons: string[];
}

export interface BenchmarkResponse {
  cases: number;
  passed: number;
  accuracy: number;
  token_savings: number;
  avg_routed_tokens: number;
  full_catalog_tokens: number;
  per_category: Record<string, BenchmarkCategoryResult>;
  details: BenchmarkDetail[];
}
