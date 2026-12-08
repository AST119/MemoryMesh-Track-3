import type {
  Dashboard,
  EvalReport,
  ExplainResponse,
  IngestResponse,
  MemoryDetail,
  MemoryInPayload,
  ReplayResponse,
  RetrievalResponse,
  Run,
} from "./types";

const API_BASE: string = import.meta.env.VITE_API_BASE ?? "";

class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body);
    } catch {
      /* keep the status text */
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as T;
}

export const api = {
  dashboard: () => request<Dashboard>("/api/dashboard"),
  memory: (id: string) => request<MemoryDetail>(`/api/memories/${id}`),
  agentRun: (id: string) => request<Run>(`/api/agents/runs/${id}`),
  retrieve: (params: URLSearchParams) => request<RetrievalResponse>(`/api/retrieve?${params}`),
  createMemory: (body: MemoryInPayload) =>
    request<IngestResponse>("/api/memories", { method: "POST", body: JSON.stringify(body) }),
  explain: (body: {
    query: string;
    project?: string;
    environment?: string;
    domain?: string;
    team?: string;
    as_of?: string;
    include_historical?: boolean;
  }) => request<ExplainResponse>("/api/explain", { method: "POST", body: JSON.stringify(body) }),
  resolveConflict: (id: string, body: { decision: string; preferred_memory_id?: string; note?: string }) =>
    request<{ conflict: unknown; metrics: unknown; message: string }>(`/api/conflicts/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  replay: () => request<ReplayResponse>("/api/demo/replay", { method: "POST" }),
  runEvaluation: () => request<EvalReport>("/api/eval/run", { method: "POST" }),
};

export { ApiError };
