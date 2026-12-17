// Run event state: ordered, de-duplicated by sequence, snapshot-aware.
// The pure reducer is unit-tested; the hook wires it to REST replay + SSE.

import { useEffect, useRef, useState } from "react";

import { api, EVENT_TYPES, type EventPage, type RunEvent } from "./api";

export const TERMINAL = new Set(["run.completed", "run.failed", "run.cancelled"]);

export interface StreamState {
  events: RunEvent[];
  lastSequence: number;
  terminal: boolean;
  resyncs: number;
}

export const emptyStream: StreamState = { events: [], lastSequence: 0, terminal: false, resyncs: 0 };

/** Append one event; duplicates and out-of-order replays (seq <= last) are ignored. */
export function applyEvent(state: StreamState, event: RunEvent): StreamState {
  if (event.sequence <= state.lastSequence) return state;
  return {
    ...state,
    events: [...state.events, event],
    lastSequence: event.sequence,
    terminal: state.terminal || TERMINAL.has(event.event_type),
  };
}

/** Merge a REST replay page (used at start and after snapshot.required). */
export function applyPage(state: StreamState, page: EventPage): StreamState {
  return [...page.events]
    .sort((a, b) => a.sequence - b.sequence)
    .reduce(applyEvent, state);
}

/** snapshot.required: drop local state; the caller re-reads from the server. */
export function resetForSnapshot(state: StreamState): StreamState {
  return { ...emptyStream, resyncs: state.resyncs + 1 };
}

async function replayAll(projectId: string, runId: string, from: StreamState) {
  let state = from;
  for (let guard = 0; guard < 100; guard += 1) {
    const page = await api.events(projectId, runId, state.lastSequence);
    if (page.snapshot_required) return resetForSnapshot(state);
    state = applyPage(state, page);
    if (page.events.length === 0 || state.lastSequence >= page.last_sequence) break;
  }
  return state;
}

/**
 * REST replay first, then SSE from the last sequence. The browser's EventSource
 * reconnects with Last-Event-ID by itself; when the server answers
 * snapshot.required we reset and replay from REST before reopening.
 */
export function useRunStream(
  projectId: string | null,
  runId: string | null,
  onChange: (event: RunEvent | null) => void,
): StreamState {
  const [state, setState] = useState<StreamState>(emptyStream);
  const stateRef = useRef(state);
  const changeRef = useRef(onChange);
  changeRef.current = onChange;

  useEffect(() => {
    if (!projectId || !runId) return;
    let source: EventSource | null = null;
    let cancelled = false;
    let retry: ReturnType<typeof setTimeout> | undefined;

    const commit = (next: StreamState) => {
      stateRef.current = next;
      setState(next);
    };

    const open = () => {
      if (cancelled || stateRef.current.terminal) return;
      source = new EventSource(api.streamUrl(projectId, runId, stateRef.current.lastSequence));
      for (const type of EVENT_TYPES) {
        source.addEventListener(type, (message) => {
          const event = JSON.parse((message as MessageEvent).data) as RunEvent;
          const next = applyEvent(stateRef.current, event);
          if (next !== stateRef.current) {
            commit(next);
            changeRef.current(event);
          }
          if (next.terminal) source?.close();
        });
      }
      source.addEventListener("snapshot.required", () => {
        source?.close();
        void resync();
      });
      source.onerror = () => {
        // CONNECTING: the browser retries with Last-Event-ID. CLOSED: reopen ourselves.
        if (source?.readyState === EventSource.CLOSED && !stateRef.current.terminal) {
          retry = setTimeout(open, 2000);
        }
      };
    };

    const resync = async () => {
      const next = await replayAll(projectId, runId, resetForSnapshot(stateRef.current));
      if (cancelled) return;
      commit(next);
      changeRef.current(null);
      open();
    };

    commit(emptyStream);
    void replayAll(projectId, runId, emptyStream).then((next) => {
      if (cancelled) return;
      commit(next);
      changeRef.current(null);
      open();
    });
    return () => {
      cancelled = true;
      clearTimeout(retry);
      source?.close();
    };
  }, [projectId, runId]);

  return state;
}
