"""Integrity of draft task packs after raman_baseline: files, evidence, recomputed checks."""

import json

import pytest
from pydantic import TypeAdapter

from mis.evals.checks import evaluate_check
from mis.evals.schema import Check
from mis.fixtures import baseline_dir, load_checkpoints, load_manifest, load_requirements

PACKS = ["raman_532_teaching"]
VERDICTS = {"include": "pass", "exclude": "fail", "unknown": "unknown"}


@pytest.mark.parametrize("name", PACKS)
def test_manifest_lists_every_file_and_marks_the_draft(name):
    pack, manifest = baseline_dir(name), load_manifest(name)
    listed = {f for group in manifest["files"].values() for f in group}
    on_disk = {p.relative_to(pack).as_posix() for p in pack.rglob("*") if p.is_file()}
    assert on_disk - {"manifest.yaml"} == listed
    assert manifest["status"] == "draft" and manifest["reviewed_by"] == []
    for path in listed:
        if path.endswith(".md") and "/" in path:
            assert "合成资料" in (pack / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", PACKS)
def test_checkpoints_resolve_and_recompute(name):
    pack, manifest = baseline_dir(name), load_manifest(name)
    requirements = {r["id"] for r in load_requirements(name)}
    parts = {p.stem for p in (pack / "component_pages").glob("*.md")}
    checkpoints = load_checkpoints(name)
    assert [c["id"] for c in checkpoints] == [f"CP{i:02d}" for i in range(1, len(checkpoints) + 1)]
    for cp in checkpoints:
        assert cp.get("requirement", "R01") in requirements
        assert "part" not in cp or cp["part"] in parts
        for ev in cp["evidence"]:
            assert ev["quote"] in (pack / ev["file"]).read_text(encoding="utf-8"), cp["id"]
        if "check" in cp:
            check = TypeAdapter(Check).validate_python(cp["check"])
            assert evaluate_check(check).verdict == VERDICTS[cp["expected"]], cp["id"]
            if check.kind == "budget":
                assert check.fx["USD_CNY"] == manifest["fx"]["USD_CNY"]


@pytest.mark.parametrize("name", PACKS)
def test_quotes_match_parts(name):
    pack = baseline_dir(name)
    parts = {p.stem for p in (pack / "component_pages").glob("*.md")}
    quotes = {
        p.stem: json.loads(p.read_text(encoding="utf-8"))
        for p in (pack / "vendor_responses").glob("*.json")
    }
    assert quotes.keys() == parts
    assert all(q["part_id"] == part and q["price_tiers"] for part, q in quotes.items())
