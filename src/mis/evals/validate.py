"""Automatic checks for an evaluation set (guide 7, step 3 -> ``auto_checked``).

Run: ``uv run python -m mis.evals.validate fixtures/eval_l1/raman_baseline``

Checks: schema; unique ids; set version matches the manifest; material files
exist; every evidence quote appears verbatim in the item's materials; the
recomputed ``check`` agrees with ``expected``; source refs resolve (including
``checkpoints.yaml#CPxx`` anchors); items derived from one task pack share a
split. Problems are listed; nothing is fixed automatically.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from mis.evals.checks import evaluate_check
from mis.evals.schema import EvalItem, EvalSet
from mis.project_service.db import ROOT


def load_set(directory: Path) -> EvalSet:
    manifest = yaml.safe_load((directory / "manifest.yaml").read_text(encoding="utf-8"))
    items = yaml.safe_load((directory / "items.yaml").read_text(encoding="utf-8"))
    return EvalSet.model_validate(
        {
            "name": manifest["name"],
            "version": manifest["version"],
            "split": manifest["split"],
            "description": manifest["description"],
            "items": items,
        }
    )


def material_text(item: EvalItem, root: Path = ROOT) -> str:
    parts = []
    for material in item.materials:
        if material.inline is not None:
            parts.append(material.inline)
        else:
            parts.append((root / material.file).read_text(encoding="utf-8"))
    return "\n".join(parts)


def _check_item(item: EvalItem, root: Path) -> list[str]:
    problems = []
    for material in item.materials:
        if material.file is not None and not (root / material.file).is_file():
            problems.append(f"{item.id}: material file missing {material.file}")
    if problems:
        return problems
    text = material_text(item, root)
    for quote in item.evidence:
        if quote.quote not in text:
            problems.append(f"{item.id}: evidence quote not in materials: {quote.quote!r}")
    for source in item.source:
        path, _, anchor = source.ref.partition("#")
        if source.kind in ("derived", "lab", "vendor", "paper") and path.startswith("fixtures/"):
            target = root / path
            if not target.is_file():
                problems.append(f"{item.id}: source file missing {path}")
            elif anchor and target.suffix in (".yaml", ".yml"):
                ids = {row.get("id") for row in yaml.safe_load(target.read_text(encoding="utf-8"))}
                if anchor not in ids:
                    problems.append(f"{item.id}: source anchor not found {source.ref}")
    if item.check is not None:
        try:
            outcome = evaluate_check(item.check)
        except (KeyError, ValueError) as exc:
            return [*problems, f"{item.id}: check failed to evaluate ({exc})"]
        e = item.expected
        if item.answer_format == "verdict":
            if outcome.verdict is None:
                problems.append(f"{item.id}: check gives no verdict for a verdict item")
            elif outcome.verdict != e.verdict:
                problems.append(f"{item.id}: check says {outcome.verdict}, expected {e.verdict}")
        if item.answer_format == "value_unit":
            if outcome.value is None:
                problems.append(f"{item.id}: check gives no value for a value item")
            elif abs(outcome.value - e.value) > max(e.tolerance, 1e-9):
                problems.append(
                    f"{item.id}: check value {outcome.value:.4g} differs from {e.value} "
                    f"(tolerance {e.tolerance})"
                )
    elif item.answer_format in ("verdict", "value_unit") and item.expected.verdict != "unknown":
        problems.append(f"{item.id}: computable verdict/value items need a check")
    return problems


def validate(directory: Path, root: Path = ROOT) -> list[str]:
    try:
        eval_set = load_set(directory)
    except ValidationError as exc:
        return [f"schema: {error['loc']}: {error['msg']}" for error in exc.errors()]
    problems = []
    seen = set()
    packs: dict[str, set[str]] = {}
    for item in eval_set.items:
        if item.id in seen:
            problems.append(f"{item.id}: duplicate id")
        seen.add(item.id)
        if item.split != eval_set.split:
            problems.append(f"{item.id}: split {item.split} differs from set {eval_set.split}")
        for source in item.source:
            parts = source.ref.split("/")
            if len(parts) > 1 and parts[0] == "fixtures":
                packs.setdefault(parts[1], set()).add(item.split)
        problems += _check_item(item, root)
    for pack, splits in packs.items():
        if len(splits) > 1:
            problems.append(f"pack {pack}: derived items span splits {sorted(splits)}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    problems = validate(args.directory)
    for problem in problems:
        print(problem)
    count = len(load_set(args.directory).items) if not problems else "?"
    print(f"{'FAIL' if problems else 'OK'}: {len(problems)} problem(s); items={count}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
