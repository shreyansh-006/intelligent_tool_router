import { useCallback, useState } from "react";
import { routeQuery, UnreachableError, ApiError } from "../lib/api";
import type { RouteResponse } from "../lib/types";

export type QueryStatus =
  | "idle"
  | "loading"
  | "result"
  | "clarify"
  | "out_of_scope"
  | "unreachable"
  | "error";

interface State {
  status: QueryStatus;
  data: RouteResponse | null;
  errorMessage: string | null;
  lastQuery: string;
}

const initialState: State = {
  status: "idle",
  data: null,
  errorMessage: null,
  lastQuery: "",
};

export function useRouteQuery() {
  const [state, setState] = useState<State>(initialState);

  const submit = useCallback(async (query: string) => {
    const trimmed = query.trim();
    if (!trimmed) return;
    setState((s) => ({ ...s, status: "loading", lastQuery: trimmed }));
    try {
      const data = await routeQuery(trimmed);
      let status: QueryStatus = "result";
      if (data.out_of_scope) status = "out_of_scope";
      else if (data.clarify) status = "clarify";
      setState({ status, data, errorMessage: null, lastQuery: trimmed });
    } catch (err) {
      if (err instanceof UnreachableError) {
        setState({ status: "unreachable", data: null, errorMessage: err.message, lastQuery: trimmed });
      } else if (err instanceof ApiError) {
        setState({ status: "error", data: null, errorMessage: err.message, lastQuery: trimmed });
      } else {
        setState({
          status: "error",
          data: null,
          errorMessage: err instanceof Error ? err.message : "Unexpected error",
          lastQuery: trimmed,
        });
      }
    }
  }, []);

  const reset = useCallback(() => setState(initialState), []);

  return { ...state, submit, reset };
}
