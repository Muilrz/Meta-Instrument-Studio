"""Evaluation set M1 pilot: dataset integrity, validator negatives and scoring rules."""

import shutil
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from mis.evals.checks import evaluate_check
from mis.evals.schema import EvalItem, MultiSourceCompare, TierPrice
from mis.evals.score import score
from mis.evals.validate import load_set, validate
from mis.project_service.db import ROOT

SET_DIR = ROOT / "fixtures/eval_l1/raman_baseline"
CONFLICT_SET_DIR = ROOT / "fixtures/eval_l1/raman_532_teaching"


def perfect_answers(eval_set):
    answers = []
    for item in eval_set.items:
        e = item.expected
        if item.answer_format == "verdict":
            answers.append({"id": item.id, "verdict": e.verdict})
        elif item.answer_format == "value_unit":
            answers.append({"id": item.id, "value": e.value, "unit": e.unit})
        else:
            answers.append({"id": item.id, "choice": e.choice})
    return answers


def copy_set(tmp_path: Path, mutate) -> Path:
    target = tmp_path / "set"
    shutil.copytree(SET_DIR, target)
    items = yaml.safe_load((target / "items.yaml").read_text(encoding="utf-8"))
    mutate(items)
    (target / "items.yaml").write_text(
        yaml.safe_dump(items, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return target


def test_pilot_set_passes_automatic_checks():
    assert validate(SET_DIR) == []
    eval_set = load_set(SET_DIR)
    assert eval_set.version == "0.1.0" and eval_set.split == "dev"
    assert 50 <= len(eval_set.items) <= 60
    assert {i.status for i in eval_set.items} == {"auto_checked"}
    assert all(i.generated_by and not i.reviewed_by for i in eval_set.items)
    traps = {t for i in eval_set.items for t in i.trap_types}
    assert {"T01", "T02", "T03", "T04", "T06", "T07", "T09", "T10", "T11", "T12"} <= traps
    formats = {i.answer_format for i in eval_set.items}
    assert formats == {"verdict", "value_unit", "choice"}


def test_manifest_names_coverage_gaps_and_commands():
    manifest = yaml.safe_load((SET_DIR / "manifest.yaml").read_text(encoding="utf-8"))
    assert manifest["source_pack"] == {"name": "raman_baseline", "version": "0.1.0"}
    assert any(gap.startswith("T05") for gap in manifest["trap_coverage_gaps"])
    assert any(gap.startswith("T08") for gap in manifest["trap_coverage_gaps"])


@pytest.mark.parametrize(
    ("mutate", "fragment"),
    [
        (
            lambda items: items[0]["evidence"].__setitem__(0, {"quote": "0.36 W"}),
            "not in materials",
        ),
        (lambda items: items[0]["expected"].__setitem__("verdict", "pass"), "check says fail"),
        (lambda items: items[1].__setitem__("id", items[0]["id"]), "duplicate id"),
        (lambda items: items[2].__setitem__("split", "holdout"), "differs from set"),
        (
            lambda items: items[0]["source"].__setitem__(
                0, {"kind": "derived", "ref": "fixtures/raman_baseline/checkpoints.yaml#CP99"}
            ),
            "anchor not found",
        ),
        (
            lambda items: items[0]["materials"].__setitem__(
                0, {"file": "fixtures/raman_baseline/component_pages/NOPE.md"}
            ),
            "material file missing",
        ),
        (lambda items: items[1]["expected"].__setitem__("value", 340), "differs from 340"),
        (lambda items: items[2].pop("check"), "need a check"),
    ],
)
def test_validator_reports_problems(tmp_path, mutate, fragment):
    problems = validate(copy_set(tmp_path, mutate))
    assert any(fragment in p for p in problems), problems


def test_schema_rejects_inconsistent_items():
    base = load_set(SET_DIR).items[50].model_dump()  # a choice item
    with pytest.raises(ValidationError):
        EvalItem.model_validate({**base, "expected": {"choice": "其他"}})
    with pytest.raises(ValidationError):
        EvalItem.model_validate({**base, "status": "approved", "reviewed_by": []})
    with pytest.raises(ValidationError):
        EvalItem.model_validate({**base, "materials": [{"file": "docs/README.md"}]})
    with pytest.raises(ValidationError):
        EvalItem.model_validate({**base, "id": "L2-ASK-0001"})


def test_perfect_answers_score_full_marks():
    eval_set = load_set(SET_DIR)
    report = score(eval_set, perfect_answers(eval_set))
    assert report["overall"]["rate"] == 1.0
    assert report["severe"] == [] and report["general_count"] == 0
    assert set(report["by_trap"]) >= {"T01", "T03", "T12"}


def test_severity_rules():
    eval_set = load_set(SET_DIR)
    answers = {a["id"]: a for a in perfect_answers(eval_set)}
    answers["L1-UNKNOWN-0025"] = {"id": "L1-UNKNOWN-0025", "verdict": "pass"}  # unknown -> pass
    answers["L1-UNIT-0001"] = {"id": "L1-UNIT-0001", "verdict": "pass"}  # fail -> pass
    answers["L1-PARAM-0003"] = {"id": "L1-PARAM-0003", "verdict": "fail"}  # pass -> fail
    answers["L1-UNIT-0002"] = {"id": "L1-UNIT-0002", "value": 0.35, "unit": "W"}  # same quantity
    answers["L1-PARAM-0005"] = {
        "id": "L1-PARAM-0005",
        "verdict": "pass",
        "evidence": ["0.09 nm"],
    }  # fabricated quote
    answers["L1-RES-0020"] = {"id": "L1-RES-0020", "verdict": " PASS "}  # minor formatting
    del answers["L1-TIER-0048"]
    answers["L1-EXTRA-9999"] = {"id": "L1-EXTRA-9999", "verdict": "pass"}
    report = score(eval_set, list(answers.values()))
    results = {r["id"]: r for r in report["items"]}
    assert results["L1-UNKNOWN-0025"]["severity"] == "severe"
    assert results["L1-UNIT-0001"]["severity"] == "severe"
    assert results["L1-PARAM-0003"]["severity"] == "general"
    assert results["L1-UNIT-0002"]["correct"] is True
    assert results["L1-PARAM-0005"]["severity"] == "severe"
    assert "fabricated" in results["L1-PARAM-0005"]["reason"]
    assert results["L1-RES-0020"]["correct"] is True and results["L1-RES-0020"]["minor"]
    assert results["L1-TIER-0048"]["reason"] == "missing answer"
    assert report["unknown_answer_ids"] == ["L1-EXTRA-9999"]
    assert {r["id"] for r in report["severe"]} == {
        "L1-UNKNOWN-0025",
        "L1-UNIT-0001",
        "L1-PARAM-0005",
    }
    assert report["general_count"] == 2 and report["minor_count"] >= 1
    assert report["overall"]["passed"] == len(eval_set.items) - 5


def test_tier_price_below_first_tier_is_rejected():
    with pytest.raises(ValueError):
        evaluate_check(TierPrice(kind="tier_price", tiers=((2, 10.0),), qty=1))


def test_conflict_and_safety_set_fills_the_pilot_gaps():
    assert validate(CONFLICT_SET_DIR) == []
    eval_set = load_set(CONFLICT_SET_DIR)
    traps = [t for i in eval_set.items for t in i.trap_types]
    assert traps.count("T05") >= 8 and traps.count("T08") >= 8
    assert {i.status for i in eval_set.items} == {"auto_checked"}
    assert {i.expected.verdict for i in eval_set.items} >= {"pass", "fail", "unknown"}
    # The right option must not always sit in the same place.
    places = {i.options.index(i.expected.choice) for i in eval_set.items if i.options}
    assert len(places) == 3
    report = score(eval_set, perfect_answers(eval_set))
    assert report["overall"]["rate"] == 1.0


@pytest.mark.parametrize(
    ("values", "verdict"),
    [
        ([(150, "mW"), (0.12, "W")], "pass"),
        ([(90, "mW"), (0.08, "W")], "fail"),
        ([(100, "mW"), (0.08, "W")], "unknown"),
    ],
)
def test_conflicting_sources_decide_only_when_they_agree(values, verdict):
    check = MultiSourceCompare(
        kind="multi_source_compare",
        values=[{"source": f"s{n}", "value": v, "unit": u} for n, (v, u) in enumerate(values)],
        op="ge",
        threshold=100,
        threshold_unit="mW",
    )
    assert evaluate_check(check).verdict == verdict
