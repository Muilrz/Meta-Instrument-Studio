"""build_context isolation, budget and fidelity (offline, in-memory reader)."""

import pytest

from mis.bff.demo import InMemoryProjectReader
from mis.context import (
    ContextBudgetError,
    TokenBudget,
    build_context,
    check_fidelity,
    estimate_tokens,
    render_context,
)
from mis.schemas.artifacts import AgentArtifact, Claim
from mis.schemas.evidence import Evidence
from mis.schemas.project import InstrumentProject
from mis.schemas.provenance import RunRef
from mis.schemas.questions import UserQuestion
from mis.schemas.requirements import RequirementBaseline, RequirementItem
from mis.schemas.tasks import AgentTaskBrief, OpenParam, SpecifiedParam
from mis.schemas.values import Known, Quantity, Unknown

BIG = TokenBudget(context_limit=20000, output_reserve=1024, fixed_instructions=500)
POWER = RequirementItem(
    key="R04",
    name="laser power",
    metric="laser.max_power",
    comparator="min",
    lower=450,
    unit="mW",
    verification="measure",
)
WAVE = RequirementItem(
    key="R01",
    name="center wavelength",
    metric="laser.center_wavelength",
    comparator="range",
    lower=784,
    upper=786,
    unit="nm",
    verification="datasheet",
)
SDK = RequirementItem(
    key="R09",
    name="sdk",
    metric="software.sdk",
    comparator="enum",
    allowed=("python", "c"),
    verification="review",
)


def evidence(reader, project, role, excerpt, locator="doc.md"):
    return reader.add(
        Evidence(
            project_id=project.id,
            source_type="document",
            locator=locator,
            excerpt=excerpt,
            page_or_anchor="p1",
            source_version="1",
            retrieved_by=RunRef(run_id="run-1", actor=role),
        )
    )


def artifact(reader, project, brief, value, statement="claim"):
    return reader.add(
        AgentArtifact(
            project_id=project.id,
            brief_id=brief.id,
            artifact_type=brief.specialist,
            requirement_refs=brief.requirement_refs,
            claims=(
                Claim(statement=statement, subject="LAS-A", metric="laser.max_power", value=value),
            ),
            produced_by=RunRef(run_id="run-1", actor=brief.specialist),
        )
    )


@pytest.fixture
def world():
    reader = InMemoryProjectReader()
    project = reader.add(InstrumentProject(name="Raman", current_baseline_version=1))
    reader.add(
        RequirementBaseline(
            project_id=project.id, version=1, items=(POWER, WAVE, SDK), change_note="v1"
        )
    )
    lab = reader.add(
        AgentTaskBrief(
            project_id=project.id,
            baseline_version=1,
            requirement_refs=("R04",),
            specialist="lab",
            goal="LAB-GOAL check lab lasers",
            specified_params=(SpecifiedParam(name="power", requirement_key="R04", target=POWER),),
            open_params=(OpenParam(name="linewidth", unit="nm"),),
            constraints=("no external vendors",),
        )
    )
    procurement = reader.add(
        AgentTaskBrief(
            project_id=project.id,
            baseline_version=1,
            requirement_refs=("R01", "R04"),
            specialist="procurement",
            goal="PROC-GOAL compare offers",
        )
    )
    lab_evidence = evidence(reader, project, "lab", "LAB-SECRET excerpt 500 mW")
    proc_evidence = evidence(reader, project, "procurement", "PROC-SECRET price list")
    artifact(
        reader,
        project,
        lab,
        Known(value=Quantity(value=500, unit="mW"), evidence_ids=(lab_evidence.id,)),
    )
    artifact(
        reader,
        project,
        procurement,
        Known(value=Quantity(value=480, unit="mW"), evidence_ids=(proc_evidence.id,)),
    )
    artifact(reader, project, procurement, Unknown(reason="no datasheet"), "price unknown")
    return reader, project, lab, procurement, lab_evidence, proc_evidence


def test_specialist_sees_only_its_brief_requirements_and_evidence(world):
    reader, project, lab, _, lab_evidence, proc_evidence = world
    package = build_context(reader, project.id, "lab", lab, BIG, run_id="run-1")
    text = render_context(package)
    assert package.role == "lab" and package.brief_id == lab.id and package.run_id == "run-1"
    assert [c.requirement_key for c in package.hard_constraints] == ["R04"]
    assert [e.evidence_id for e in package.evidence] == [lab_evidence.id]
    assert "LAB-SECRET" in text and "LAB-GOAL" in text
    for leaked in ("PROC-SECRET", "PROC-GOAL", proc_evidence.id, "R01", "R09"):
        assert leaked not in text
    assert package.allowed_tools == () and package.allowed_skills == ()
    assert package.memory_refs == ()
    assert "open:linewidth" in package.unknown_markers


def test_copilot_gets_summaries_gaps_and_no_raw_excerpts(world):
    reader, project, _, _, lab_evidence, proc_evidence = world
    package = build_context(reader, project.id, "copilot", None, BIG)
    text = render_context(package)
    assert {c.requirement_key for c in package.hard_constraints} == {"R01", "R04", "R09"}
    assert {e.evidence_id for e in package.evidence} == {lab_evidence.id, proc_evidence.id}
    assert all(e.excerpt is None for e in package.evidence)
    assert "LAB-SECRET" not in text and "PROC-SECRET" not in text
    assert "gap:R01" in package.unknown_markers and "gap:R04" not in package.unknown_markers
    assert any(m.startswith("unknown:") for m in package.unknown_markers)
    assert package.allowed_tools == ("task",)


def test_role_and_project_boundaries(world):
    reader, project, lab, procurement, *_ = world
    with pytest.raises(PermissionError):
        build_context(reader, project.id, "lab", procurement, BIG)
    with pytest.raises(PermissionError):
        build_context(reader, project.id, "research", None, BIG)
    other = reader.add(InstrumentProject(name="Other"))
    with pytest.raises(PermissionError):
        build_context(reader, other.id, "lab", lab, BIG)
    with pytest.raises(ValueError):
        build_context(reader, project.id, "admin", lab, BIG)
    stale = reader.add(AgentTaskBrief.model_validate({**lab.model_dump(), "status": "stale"}))
    with pytest.raises(ValueError):
        build_context(reader, project.id, "lab", stale, BIG)


def test_foreign_evidence_reference_is_excluded_and_recorded(world):
    reader, project, lab, *_ = world
    other = reader.add(InstrumentProject(name="Other"))
    foreign = evidence(reader, other, "lab", "FOREIGN-SECRET")
    artifact(
        reader, project, lab, Known(value=Quantity(value=1, unit="W"), evidence_ids=(foreign.id,))
    )
    package = build_context(reader, project.id, "lab", lab, BIG)
    assert f"foreign:{foreign.id}" in package.omitted
    assert "FOREIGN-SECRET" not in render_context(package)


def test_other_baseline_versions_are_ignored(world):
    reader, project, lab, *_ = world
    reader.add(
        RequirementBaseline(project_id=project.id, version=2, items=(POWER,), change_note="v2")
    )
    v2 = reader.add(
        AgentTaskBrief(
            project_id=project.id,
            baseline_version=2,
            requirement_refs=("R04",),
            specialist="lab",
            goal="v2",
        )
    )
    package = build_context(reader, project.id, "lab", v2, BIG)
    assert package.baseline_version == 2 and package.claim_summaries == ()


def test_answered_questions_and_their_evidence_are_included(world):
    reader, project, lab, *_ = world
    answer = evidence(reader, project, "user", "LAS-A")
    reader.add(
        UserQuestion(
            project_id=project.id,
            run_id="run-1",
            brief_id=lab.id,
            question="Which laser?",
            context="c",
            status="answered",
            answer="LAS-A",
            answered_at=answer.retrieved_at,
            answer_evidence_id=answer.id,
        )
    )
    package = build_context(reader, project.id, "lab", lab, BIG)
    assert package.questions[0].answer == "LAS-A"
    assert answer.id in {e.evidence_id for e in package.evidence}


def test_pinned_facts_survive_and_loss_is_detected(world):
    reader, project, lab, *_ = world
    package = build_context(reader, project.id, "procurement", world[3], BIG)
    text = render_context(package)
    assert check_fidelity(package, text) == ()
    pinned = text.split("<<MIS_PINNED", 1)[1].split("MIS_PINNED>>", 1)[0]
    assert check_fidelity(package, pinned) == ()  # a summary keeping only the block is enough
    lossy = pinned.replace("784", "780").replace(package.evidence[0].evidence_id, "evd_?")
    missing = check_fidelity(package, lossy)
    assert "784" in missing and package.evidence[0].evidence_id in missing


def test_enum_constraints_are_pinned(world):
    reader, project, *_ = world
    package = build_context(reader, project.id, "copilot", None, BIG)
    sdk = next(c for c in package.hard_constraints if c.requirement_key == "R09")
    assert sdk.text == "R09 sdk [software.sdk] one of python|c (must)"
    assert check_fidelity(package, render_context(package)) == ()


def test_budget_drops_only_optional_excerpts_then_fails_explicitly(world):
    reader, project, lab, _, lab_evidence, _ = world
    reader.add(Evidence.model_validate({**lab_evidence.model_dump(), "excerpt": "长" * 2000}))
    full = build_context(reader, project.id, "lab", lab, BIG)
    assert full.evidence[0].excerpt == "长" * 600 and full.omitted == ()
    required = estimate_tokens(
        render_context(
            full.model_copy(
                update={"evidence": (full.evidence[0].model_copy(update={"excerpt": None}),)}
            )
        )
    )
    tight = TokenBudget(context_limit=required + 10, output_reserve=0, fixed_instructions=0)
    trimmed = build_context(reader, project.id, "lab", lab, tight)
    assert trimmed.evidence[0].excerpt is None
    assert trimmed.omitted == (f"excerpt:{lab_evidence.id}",)
    assert trimmed.evidence[0].evidence_id == lab_evidence.id
    assert check_fidelity(trimmed, render_context(trimmed)) == ()
    assert trimmed.budget.used <= trimmed.budget.available
    with pytest.raises(ContextBudgetError):
        build_context(
            reader,
            project.id,
            "lab",
            lab,
            TokenBudget(context_limit=50, output_reserve=0, fixed_instructions=0),
        )


def test_package_hash_is_deterministic_and_content_sensitive(world):
    reader, project, lab, *_ = world
    first = build_context(reader, project.id, "lab", lab, BIG, run_id="run-1")
    again = build_context(reader, project.id, "lab", lab, BIG, run_id="run-1")
    other = build_context(reader, project.id, "lab", lab, BIG, run_id="run-2")
    assert first.content_sha256 == again.content_sha256 != other.content_sha256
    assert len(first.content_sha256) == 64


def test_estimator_is_conservative_for_cjk():
    assert estimate_tokens("abcd") == 1 and estimate_tokens("激光功率") == 4
    with pytest.raises(ValueError):
        TokenBudget(context_limit=100, output_reserve=60, fixed_instructions=40)
