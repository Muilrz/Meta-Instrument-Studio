import { describe, expect, it } from "vitest";

import type { EventType, RunEvent } from "./api";
import { applyEvent, applyPage, emptyStream, resetForSnapshot } from "./runStream";

function event(sequence: number, event_type: EventType = "message.delta"): RunEvent {
  return {
    schema_version: 1,
    event_id: `evt_${sequence}`,
    sequence,
    event_type,
    project_id: "prj",
    thread_id: "thr",
    run_id: "run",
    task_id: null,
    trace_id: null,
    occurred_at: "2026-12-17T00:00:00Z",
    payload: {},
    refs: [],
  };
}

describe("run stream reducer", () => {
  it("appends in order and ignores duplicates or replays", () => {
    let state = applyEvent(emptyStream, event(1, "run.started"));
    state = applyEvent(state, event(2));
    const same = applyEvent(state, event(2));
    expect(same).toBe(state);
    expect(applyEvent(state, event(1))).toBe(state);
    expect(state.events.map((e) => e.sequence)).toEqual([1, 2]);
    expect(state.lastSequence).toBe(2);
  });

  it("marks terminal events", () => {
    const state = [event(1), event(2, "run.cancelled")].reduce(applyEvent, emptyStream);
    expect(state.terminal).toBe(true);
    expect(applyEvent(emptyStream, event(1, "run.updated")).terminal).toBe(false);
  });

  it("merges an unordered REST page with live events", () => {
    const live = applyEvent(emptyStream, event(2));
    const merged = applyPage(live, { events: [event(3), event(1), event(2)], last_sequence: 3, snapshot_required: false });
    expect(merged.events.map((e) => e.sequence)).toEqual([2, 3]);
    const fresh = applyPage(emptyStream, { events: [event(3), event(1), event(2)], last_sequence: 3, snapshot_required: false });
    expect(fresh.events.map((e) => e.sequence)).toEqual([1, 2, 3]);
  });

  it("resets local state when the server requires a snapshot", () => {
    const state = [event(1), event(2)].reduce(applyEvent, emptyStream);
    const reset = resetForSnapshot(state);
    expect(reset.events).toEqual([]);
    expect(reset.lastSequence).toBe(0);
    expect(reset.resyncs).toBe(1);
  });
});
