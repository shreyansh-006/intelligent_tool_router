import type {
  RouteResponse,
  RouteFormat,
  CatalogAvailable,
  CatalogLoadResponse,
  HealthResponse,
  BenchmarkResponse,
} from "./types";

export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ||
  "http://localhost:8000";

/**
 * Thrown when the router backend cannot be reached at all (connection
 * refused / network error / DNS failure). Distinguished from ApiError so
 * the UI can show a "is it running?" state instead of a generic error.
 */
export class UnreachableError extends Error {
  baseUrl: string;

  constructor(baseUrl: string) {
    super(`Cannot reach the router at ${baseUrl}`);
    this.name = "UnreachableError";
    this.baseUrl = baseUrl;
  }
}

/** Thrown when the backend responded, but with a non-2xx status. */
export class ApiError extends Error {
  status: number;
  body: string;

  constructor(status: number, body: string) {
    super(`API error ${status}: ${body}`);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers || {}),
      },
    });
  } catch {
    // fetch throws TypeError on network failure (server down, CORS block, etc.)
    throw new UnreachableError(API_BASE_URL);
  }

  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new ApiError(res.status, body);
  }

  return (await res.json()) as T;
}

export function routeQuery(
  query: string,
  format: RouteFormat = "native",
  context?: Record<string, unknown>,
): Promise<RouteResponse> {
  return request<RouteResponse>("/api/v1/route", {
    method: "POST",
    body: JSON.stringify({ query, format, ...(context ? { context } : {}) }),
  });
}

export function getAvailableCatalogs(): Promise<CatalogAvailable> {
  return request<CatalogAvailable>("/api/v1/catalog/available");
}

export function loadCatalog(name: string): Promise<CatalogLoadResponse> {
  return request<CatalogLoadResponse>("/api/v1/catalog/load", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/v1/health");
}

export function runBenchmark(categories?: string[]): Promise<BenchmarkResponse> {
  return request<BenchmarkResponse>("/api/v1/benchmark", {
    method: "POST",
    body: JSON.stringify(categories ? { categories } : {}),
  });
}
