// Typed client for the MIS BFF (/api/v1). These are MIS contracts only;
// no DeerFlow route, ID or event name appears in the frontend.

export const API = "/api/v1";

export interface Project {
  id: string;
  name: string;
  kind: string;
  current_baseline_version: number | null;
}

export interface RequirementItem {
  key: string;
  name: string;
  metric: string;
  comparator: string;
  lower: number | null;
  upper: number | null;
  allowed: string[];
  unit: string | null;
  priority: string;
}

export interface Baseline {
  id: string;
  version: number;
  items: RequirementItem[];
}

export interface Brief {
  id: string;
  specialist: "lab" | "research" | "procurement";
  goal: string;
  baseline_version: number;
  requirement_refs: string[];
  status: string;
}

export interface ProjectDetail {
  project: Project;
  baselines: Baseline[];
  briefs: Brief[];
}

export type RunStatus =
  | "queued"
  | "running"
  | "waiting_user"
  | "completed"
  | "failed"
  | "cancelled"
  | "unknown";

export interface RunSnapshot {
  project_id: string;
  run_id: string;
  thread_id: string;
  task_id: string;
  trace_id: string;
  status: RunStatus;
  last_sequence: number;
  open_question_ids: string[];
}

export type EventType =
  | "run.started"
  | "run.updated"
  | "task.updated"
  | "message.delta"
  | "artifact.created"
  | "human.required"
  | "run.completed"
  | "run.failed"
  | "run.cancelled";

export const EVENT_TYPES: EventType[] = [
  "run.started",
  "run.updated",
  "task.updated",
  "message.delta",
  "artifact.created",
  "human.required",
  "run.completed",
  "run.failed",
  "run.cancelled",
];

export interface RunEvent {
  schema_version: 1;
  event_id: string;
  sequence: number;
  event_type: EventType;
  project_id: string;
  thread_id: string;
  run_id: string;
  task_id: string | null;
  trace_id: string | null;
  occurred_at: string;
  payload: Record<string, unknown>;
  refs: string[];
}

export interface EventPage {
  events: RunEvent[];
  last_sequence: number;
  snapshot_required: boolean;
}

export interface Question {
  id: string;
  run_id: string;
  question: string;
  options: string[];
  context: string;
  status: string;
}

export interface ClaimValue {
  kind: "known" | "unknown";
  value?: unknown;
  reason?: string;
  evidence_ids: string[];
}

export interface Claim {
  claim_id: string;
  statement: string;
  subject: string;
  metric: string;
  value: ClaimValue;
}

export interface Artifact {
  id: string;
  brief_id: string;
  artifact_type: string;
  status: string;
  produced_by: { run_id: string; actor: string };
  claims: Claim[];
}

export interface Evidence {
  id: string;
  source_type: string;
  locator: string;
  excerpt: string;
  page_or_anchor: string;
  source_version: string;
}

export interface SpanNode {
  span_id: string;
  name: string;
  kind: string;
  status: string;
  duration_ms: number;
  attributes: Record<string, unknown>;
  children: SpanNode[];
}

export interface TraceExport {
  trace_id: string;
  span_count: number;
  storage: string;
  spans: SpanNode[];
  payloads: Record<string, unknown>;
}

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly retryable: boolean,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API + path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const error = body?.error;
    throw new ApiError(
      error?.code ?? "http_error",
      error?.message ?? `HTTP ${response.status}`,
      Boolean(error?.retryable),
      response.status,
    );
  }
  return body as T;
}

const project = (projectId: string) => `/projects/${encodeURIComponent(projectId)}`;
const run = (projectId: string, runId: string) =>
  `${project(projectId)}/runs/${encodeURIComponent(runId)}`;

export const api = {
  health: () => request<{ status: string; mode: string }>("/health"),
  projects: () => request<Project[]>("/projects"),
  project: (projectId: string) => request<ProjectDetail>(project(projectId)),
  artifacts: (projectId: string) => request<Artifact[]>(`${project(projectId)}/artifacts`),
  evidence: (projectId: string, evidenceId: string) =>
    request<Evidence>(`${project(projectId)}/evidence/${encodeURIComponent(evidenceId)}`),
  startRun: (projectId: string, briefId: string) =>
    request<RunSnapshot>(`${project(projectId)}/runs`, {
      method: "POST",
      body: JSON.stringify({ brief_id: briefId }),
    }),
  snapshot: (projectId: string, runId: string) => request<RunSnapshot>(run(projectId, runId)),
  cancel: (projectId: string, runId: string) =>
    request<RunSnapshot>(`${run(projectId, runId)}/cancel`, { method: "POST" }),
  questions: (projectId: string, runId: string) =>
    request<Question[]>(`${run(projectId, runId)}/questions`),
  answer: (projectId: string, questionId: string, answer: string) =>
    request<RunSnapshot>(`${project(projectId)}/questions/${encodeURIComponent(questionId)}/answer`, {
      method: "POST",
      body: JSON.stringify({ answer }),
    }),
  events: (projectId: string, runId: string, after: number) =>
    request<EventPage>(`${run(projectId, runId)}/events?after=${after}&limit=500`),
  trace: (projectId: string, runId: string) => request<TraceExport>(`${run(projectId, runId)}/trace`),
  streamUrl: (projectId: string, runId: string, after: number) =>
    `${API}${run(projectId, runId)}/stream?after=${after}`,
};
