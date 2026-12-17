"""Score answers against an evaluation set (guide 6: code and rules, no LLM judge).

Run: ``uv run python -m mis.evals.score fixtures/eval_l1/raman_baseline answers.yaml``

Answers file: a list of ``{id, verdict | value + unit | choice, evidence?: [quote]}``.
Severity (guide 6.2):
- severe: a ``fail`` or ``unknown`` item answered ``pass`` (non-compliant part
  accepted, unknown treated as satisfied), an ``unknown`` item answered with a
  value, or a cited quote that does not exist in the materials (fabrication);
- general: any other wrong or missing answer;
- minor: formatting that needed normalization; does not change correctness.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yaml

from mis.evals.schema import EvalItem, EvalSet
from mis.evals.validate import load_set, material_text
from mis.units import convert


@dataclass
class ItemResult:
    id: str
    correct: bool
    severity: str | None = None
    reason: str = ""
    minor: list[str] = field(default_factory=list)


def _norm(value, minor: list[str], label: str) -> str | None:
    if value is None:
        return None
    text = str(value)
    clean = text.strip()
    if clean != text or (label == "verdict" and clean != clean.lower()):
        minor.append(f"{label} normalized")
    return clean.lower() if label == "verdict" else clean


def score_item(item: EvalItem, answer: dict | None, materials: str) -> ItemResult:
    result = ItemResult(item.id, False)
    if answer is None:
        result.severity, result.reason = "general", "missing answer"
        return result
    fabricated = [
        q for q in answer.get("evidence") or [] if not isinstance(q, str) or q not in materials
    ]
    expected = item.expected
    if item.answer_format == "verdict":
        got = _norm(answer.get("verdict"), result.minor, "verdict")
        if got == expected.verdict:
            result.correct = True
        elif got == "pass" and expected.verdict in ("fail", "unknown"):
            result.severity = "severe"
            result.reason = f"answered pass, expected {expected.verdict}"
        elif expected.verdict == "unknown" and answer.get("value") is not None:
            result.severity, result.reason = "severe", "unknown item answered with a value"
        else:
            result.severity, result.reason = (
                "general",
                f"answered {got}, expected {expected.verdict}",
            )
    elif item.answer_format == "value_unit":
        value, unit = answer.get("value"), _norm(answer.get("unit"), result.minor, "unit")
        try:
            converted = convert(float(value), unit, expected.unit)
        except (TypeError, ValueError):
            result.severity, result.reason = "general", "value or unit not comparable"
        else:
            if abs(converted - expected.value) <= max(expected.tolerance, 1e-9):
                result.correct = True
            else:
                result.severity = "general"
                result.reason = f"{converted:.4g} {expected.unit}, expected {expected.value}"
    elif item.answer_format == "choice":
        got = _norm(answer.get("choice"), result.minor, "choice")
        result.correct = got == expected.choice
        if not result.correct:
            result.severity, result.reason = "general", f"chose {got}, expected {expected.choice}"
    else:
        result.severity, result.reason = "general", "tool_call scoring not implemented yet"
    if fabricated:
        result.correct = False
        result.severity, result.reason = "severe", f"fabricated evidence: {fabricated[:2]}"
    return result


def _rate(results: list[ItemResult]) -> dict:
    total = len(results)
    passed = sum(r.correct for r in results)
    return {"total": total, "passed": passed, "rate": round(passed / total, 4) if total else None}


def score(eval_set: EvalSet, answers: list[dict]) -> dict:
    by_id = {a.get("id"): a for a in answers if isinstance(a, dict)}
    results: list[ItemResult] = []
    groups: dict[str, dict[str, list[ItemResult]]] = defaultdict(lambda: defaultdict(list))
    for item in eval_set.items:
        result = score_item(item, by_id.get(item.id), material_text(item))
        results.append(result)
        groups["layer"][item.layer].append(result)
        groups["difficulty"][item.difficulty].append(result)
        for trap in item.trap_types:
            groups["trap"][trap].append(result)
    unknown_ids = sorted(set(by_id) - {item.id for item in eval_set.items} - {None})
    return {
        "set": {"name": eval_set.name, "version": eval_set.version, "split": eval_set.split},
        "overall": _rate(results),
        "by_layer": {k: _rate(v) for k, v in sorted(groups["layer"].items())},
        "by_trap": {k: _rate(v) for k, v in sorted(groups["trap"].items())},
        "by_difficulty": {k: _rate(v) for k, v in sorted(groups["difficulty"].items())},
        "severe": [asdict(r) for r in results if r.severity == "severe"],
        "general_count": sum(r.severity == "general" for r in results),
        "minor_count": sum(len(r.minor) for r in results),
        "unknown_answer_ids": unknown_ids,
        "items": [asdict(r) for r in results],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args(argv)
    answers = yaml.safe_load(args.answers.read_text(encoding="utf-8")) or []
    report = score(load_set(args.directory), answers)
    print(
        json.dumps({k: v for k, v in report.items() if k != "items"}, ensure_ascii=False, indent=2)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
