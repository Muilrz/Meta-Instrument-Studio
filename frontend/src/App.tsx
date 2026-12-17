import { useCallback, useEffect, useState } from "react";

import {
  api,
  ApiError,
  type Artifact,
  type Brief,
  type Evidence,
  type Project,
  type ProjectDetail,
  type Question,
  type RunEvent,
  type RunSnapshot,
  type SpanNode,
  type TraceExport,
} from "./api";
import { useRunStream } from "./runStream";

const ROLE_LABEL: Record<string, string> = {
  lab: "Lab",
  research: "Research",
  procurement: "Procurement",
  copilot: "Copilot",
  unknown: "未知角色",
};

const STATUS_LABEL: Record<string, string> = {
  queued: "排队中",
  running: "运行中",
  waiting_user: "等待你回答",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
  unknown: "状态未知",
};

function describe(event: RunEvent): string {
  const p = event.payload;
  switch (event.event_type) {
    case "task.updated":
      return `${ROLE_LABEL[String(p.role)] ?? p.role} 任务 ${String(p.state)}`;
    case "message.delta":
      return String(p.text ?? "");
    case "artifact.created":
      return `${ROLE_LABEL[String(p.role)] ?? p.role} 产出 draft ${event.refs[0] ?? ""}`;
    case "human.required":
      return `需要回答：${String(p.question ?? "")}`;
    case "run.updated":
      return `状态：${STATUS_LABEL[String(p.status)] ?? p.status}`;
    default:
      return event.event_type;
  }
}

function formatValue(artifactClaim: Artifact["claims"][number]): string {
  const v = artifactClaim.value;
  if (v.kind === "unknown") return `未知（${v.reason ?? ""}）`;
  const inner = v.value as { value?: number; lower?: number; upper?: number; unit?: string } | string;
  if (typeof inner === "string") return inner;
  if (inner.value !== undefined) return `${inner.value} ${inner.unit ?? ""}`;
  return `${inner.lower}..${inner.upper} ${inner.unit ?? ""}`;
}

function SpanTree({ node }: { node: SpanNode }) {
  return (
    <li>
      <span className={`span span-${node.status.toLowerCase()}`}>
        [{node.kind}] {node.name}
      </span>{" "}
      <small>
        {node.duration_ms} ms {node.status}
      </small>
      {node.children.length > 0 && (
        <ul>
          {node.children.map((child) => (
            <SpanTree key={child.span_id} node={child} />
          ))}
        </ul>
      )}
    </li>
  );
}

export function App() {
  const [mode, setMode] = useState<string>("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ProjectDetail | null>(null);
  const [run, setRun] = useState<RunSnapshot | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [trace, setTrace] = useState<TraceExport | null>(null);
  const [freeAnswer, setFreeAnswer] = useState("");
  const [error, setError] = useState<string | null>(null);

  const guard = useCallback(async (work: () => Promise<void>) => {
    try {
      setError(null);
      await work();
    } catch (exc) {
      setError(exc instanceof ApiError ? `${exc.code}：${exc.message}` : String(exc));
    }
  }, []);

  useEffect(() => {
    void guard(async () => {
      setMode((await api.health()).mode);
      const list = await api.projects();
      setProjects(list);
      setProjectId((current) => current ?? list[0]?.id ?? null);
    });
  }, [guard]);

  useEffect(() => {
    if (!projectId) return;
    void guard(async () => {
      setDetail(await api.project(projectId));
      setArtifacts(await api.artifacts(projectId));
    });
  }, [projectId, guard]);

  const refresh = useCallback(
    (event: RunEvent | null) => {
      if (!projectId || !run) return;
      const kinds = ["run.updated", "human.required", "artifact.created"];
      if (event && !kinds.includes(event.event_type) && !event.event_type.startsWith("run.")) return;
      void guard(async () => {
        setRun(await api.snapshot(projectId, run.run_id));
        setQuestions(await api.questions(projectId, run.run_id));
        if (!event || event.event_type === "artifact.created" || event.event_type === "run.completed") {
          setArtifacts(await api.artifacts(projectId));
        }
      });
    },
    [projectId, run, guard],
  );

  const stream = useRunStream(projectId, run?.run_id ?? null, refresh);

  const start = (brief: Brief) =>
    guard(async () => {
      if (!projectId) return;
      setTrace(null);
      setEvidence(null);
      setQuestions([]);
      setRun(await api.startRun(projectId, brief.id));
    });

  const answer = (question: Question, text: string) =>
    guard(async () => {
      if (!projectId || !text.trim()) return;
      setRun(await api.answer(projectId, question.id, text.trim()));
      setFreeAnswer("");
      setQuestions([]);
    });

  const cancel = () =>
    guard(async () => {
      if (projectId && run) setRun(await api.cancel(projectId, run.run_id));
    });

  const showEvidence = (id: string) =>
    guard(async () => {
      if (projectId) setEvidence(await api.evidence(projectId, id));
    });

  const loadTrace = () =>
    guard(async () => {
      if (projectId && run) setTrace(await api.trace(projectId, run.run_id));
    });

  const baseline = detail?.baselines[detail.baselines.length - 1];
  const runArtifacts = run ? artifacts.filter((a) => a.produced_by.run_id === run.run_id) : artifacts;

  return (
    <div className="page">
      <header>
        <h1>MIS 验证页（P2）</h1>
        {mode === "demo" && <span className="badge">演示数据，不是真实 Runtime</span>}
        {mode === "deerflow" && <span className="badge live">已接 DeerFlow</span>}
        <select value={projectId ?? ""} onChange={(e) => setProjectId(e.target.value)}>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </header>
      {error && <div className="error">请求失败 {error}</div>}

      <main>
        <section>
          <h2>需求基线 {baseline ? `v${baseline.version}` : ""}</h2>
          <ul className="plain">
            {baseline?.items.map((item) => (
              <li key={item.key}>
                <b>{item.key}</b> {item.name}：{item.comparator}{" "}
                {item.lower ?? ""}
                {item.upper !== null ? `..${item.upper}` : ""} {item.unit ?? item.allowed.join("|")}
              </li>
            ))}
          </ul>
          <h2>Brief</h2>
          <ul className="plain">
            {detail?.briefs.map((brief) => (
              <li key={brief.id} className="brief">
                <span>
                  <b>{ROLE_LABEL[brief.specialist]}</b> {brief.goal}
                </span>
                <button onClick={() => void start(brief)} disabled={brief.status === "stale"}>
                  启动运行
                </button>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h2>运行</h2>
          {!run && <p className="muted">选择一个 Brief 启动运行。</p>}
          {run && (
            <>
              <div className="run-head">
                <span className={`status status-${run.status}`}>{STATUS_LABEL[run.status] ?? run.status}</span>
                <button onClick={() => void cancel()} disabled={stream.terminal}>
                  取消
                </button>
                <button onClick={() => void loadTrace()}>查看 Trace</button>
              </div>
              <dl className="ids">
                <dt>run_id</dt>
                <dd>{run.run_id}</dd>
                <dt>trace_id</dt>
                <dd>{run.trace_id}</dd>
                <dt>已收事件</dt>
                <dd>
                  {stream.lastSequence}
                  {stream.resyncs > 0 && `（重新同步 ${stream.resyncs} 次）`}
                </dd>
              </dl>
              {questions.map((q) => (
                <div key={q.id} className="question">
                  <p>
                    <b>需要你回答：</b>
                    {q.question}
                  </p>
                  <small>{q.context}</small>
                  <div className="options">
                    {q.options.map((option) => (
                      <button key={option} onClick={() => void answer(q, option)}>
                        {option}
                      </button>
                    ))}
                    {q.options.length === 0 && (
                      <>
                        <input value={freeAnswer} onChange={(e) => setFreeAnswer(e.target.value)} />
                        <button onClick={() => void answer(q, freeAnswer)}>提交</button>
                      </>
                    )}
                  </div>
                </div>
              ))}
              <ol className="events">
                {stream.events.map((event) => (
                  <li key={event.sequence} className={`ev ev-${event.event_type.replace(".", "-")}`}>
                    <span className="seq">#{event.sequence}</span>
                    <span className="type">{event.event_type}</span>
                    <span>{describe(event)}</span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </section>

        <section>
          <h2>Artifact（draft，未审核）</h2>
          {runArtifacts.length === 0 && <p className="muted">暂无。</p>}
          {runArtifacts.map((artifact) => (
            <div key={artifact.id} className="artifact">
              <p>
                <b>{ROLE_LABEL[artifact.produced_by.actor] ?? artifact.produced_by.actor}</b>{" "}
                <small>
                  {artifact.id} · {artifact.status}
                </small>
              </p>
              <ul className="plain">
                {artifact.claims.map((claim) => (
                  <li key={claim.claim_id}>
                    {claim.subject} {claim.metric} = {formatValue(claim)}{" "}
                    {claim.value.evidence_ids.map((id) => (
                      <button key={id} className="link" onClick={() => void showEvidence(id)}>
                        证据
                      </button>
                    ))}
                  </li>
                ))}
              </ul>
            </div>
          ))}
          {evidence && (
            <div className="evidence">
              <p>
                <b>证据</b> <small>{evidence.id}</small>
              </p>
              <p>
                {evidence.source_type} · {evidence.locator}#{evidence.page_or_anchor} · 版本 {evidence.source_version}
              </p>
              <blockquote>{evidence.excerpt}</blockquote>
            </div>
          )}
          {trace && (
            <div className="trace">
              <p>
                <b>Trace</b> <small>
                  {trace.span_count} 个 Span · {trace.storage}
                </small>
              </p>
              <ul className="tree">
                {trace.spans.map((node) => (
                  <SpanTree key={node.span_id} node={node} />
                ))}
              </ul>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
