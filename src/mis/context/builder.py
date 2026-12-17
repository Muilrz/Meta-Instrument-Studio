"""Assemble the business context a role may see; DeerFlow manages runtime history.

``build_context`` selects facts by project, role and baseline; it does not
summarize conversation history (DeerFlow's native middleware does that). The
package keeps the facts that must survive compression in one pinned block:
specified parameters, hard constraints with units, unknown markers and
Evidence IDs. ``check_fidelity`` verifies that a text (for example a history
after native summarization) still contains every pinned fact.

Budget rule (3.2): required content must fit or ``ContextBudgetError`` is
raised for the Copilot to split the task; only optional evidence excerpts are
dropped, and each drop is listed in ``omitted``. Token counts are a
conservative estimate (``ESTIMATOR``), not the model tokenizer.

Not yet wired into the Adapter's submission path, which still sends the brief
payload verified in P2; the live compression check runs on a Docker machine.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import Field, model_validator

from mis.agents.profiles import SPECIALISTS, deerflow_profiles
from mis.schemas.artifacts import AgentArtifact
from mis.schemas.base import Model, Text
from mis.schemas.evidence import Evidence
from mis.schemas.project import InstrumentProject
from mis.schemas.questions import UserQuestion
from mis.schemas.requirements import RequirementBaseline, RequirementItem
from mis.schemas.tasks import AgentTaskBrief, OpenParam
from mis.schemas.values import Known, Quantity, QuantityRange

PACKAGE_VERSION = 1
ESTIMATOR = "mis-estimate-v1: ASCII 4 chars/token, other characters 1 token each"
MAX_EXCERPT_CHARS = 600
PINNED_BEGIN = "<<MIS_PINNED"
PINNED_END = "MIS_PINNED>>"
Role = Literal["copilot", "lab", "research", "procurement"]
INACTIVE = {"rejected", "stale"}


class ContextBudgetError(ValueError):
    """Required task facts do not fit; the task must be split, not truncated."""

    def __init__(self, required: int, available: int):
        super().__init__(f"required context {required} tokens exceeds available {available}")
        self.required = required
        self.available = available


class TokenBudget(Model):
    context_limit: int = Field(gt=0)
    output_reserve: int = Field(ge=0)
    fixed_instructions: int = Field(ge=0)

    @model_validator(mode="after")
    def positive_space(self):
        if self.available <= 0:
            raise ValueError("budget leaves no space for business context")
        return self

    @property
    def available(self) -> int:
        return self.context_limit - self.output_reserve - self.fixed_instructions


class HardConstraint(Model):
    requirement_key: Text
    name: Text
    metric: Text
    comparator: Text
    lower: float | None = None
    upper: float | None = None
    allowed: tuple[Text, ...] = ()
    unit: Text | None = None
    priority: Text
    text: Text


class SpecifiedRef(Model):
    name: Text
    requirement_key: Text


class EvidenceRef(Model):
    evidence_id: Text
    source_type: Text
    locator: Text
    page_or_anchor: Text
    excerpt: str | None = None


class ClaimSummary(Model):
    artifact_id: Text
    role: Text
    claim_id: Text
    subject: Text
    metric: Text
    statement: Text
    value: Text
    kind: Literal["known", "unknown"]
    evidence_ids: tuple[Text, ...] = ()


class QuestionRef(Model):
    question_id: Text
    question: Text
    status: Text
    answer: str | None = None
    answer_evidence_id: str | None = None


class BudgetUsage(Model):
    context_limit: int
    output_reserve: int
    fixed_instructions: int
    available: int
    used: int
    estimator: Text = ESTIMATOR


class ContextPackage(Model):
    package_version: Literal[1] = PACKAGE_VERSION
    project_id: Text
    run_id: str | None = None
    role: Role
    brief_id: str | None = None
    baseline_version: int
    goal: str | None = None
    constraints: tuple[Text, ...] = ()
    acceptance: tuple[Text, ...] = ()
    specified_params: tuple[SpecifiedRef, ...] = ()
    open_params: tuple[OpenParam, ...] = ()
    hard_constraints: tuple[HardConstraint, ...] = ()
    unknown_markers: tuple[Text, ...] = ()
    evidence: tuple[EvidenceRef, ...] = ()
    claim_summaries: tuple[ClaimSummary, ...] = ()
    questions: tuple[QuestionRef, ...] = ()
    memory_refs: tuple[Text, ...] = ()
    allowed_skills: tuple[Text, ...] = ()
    allowed_tools: tuple[Text, ...] = ()
    budget: BudgetUsage
    omitted: tuple[Text, ...] = ()
    content_sha256: str = ""


def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    return -(-ascii_chars // 4) + (len(text) - ascii_chars)


def _num(value: float) -> str:
    return f"{value:g}"


def _constraint_text(item: RequirementItem) -> str:
    unit = f" {item.unit}" if item.unit else ""
    bound = {
        "min": lambda: f">= {_num(item.lower)}{unit}",
        "max": lambda: f"<= {_num(item.upper)}{unit}",
        "range": lambda: f"{_num(item.lower)}..{_num(item.upper)}{unit}",
        "covers": lambda: f"covers {_num(item.lower)}..{_num(item.upper)}{unit}",
        "enum": lambda: "one of " + "|".join(item.allowed),
    }[item.comparator]()
    return f"{item.key} {item.name} [{item.metric}] {bound} ({item.priority})"


def _constraint(item: RequirementItem) -> HardConstraint:
    return HardConstraint(
        requirement_key=item.key,
        name=item.name,
        metric=item.metric,
        comparator=item.comparator,
        lower=item.lower,
        upper=item.upper,
        allowed=item.allowed,
        unit=item.unit,
        priority=item.priority,
        text=_constraint_text(item),
    )


def _value_text(claim) -> tuple[str, str]:
    value = claim.value
    if not isinstance(value, Known):
        return f"unknown: {value.reason}", "unknown"
    inner = value.value
    if isinstance(inner, Quantity):
        return f"{_num(inner.value)} {inner.unit}", "known"
    if isinstance(inner, QuantityRange):
        return f"{_num(inner.lower)}..{_num(inner.upper)} {inner.unit}", "known"
    return str(inner), "known"


def _summaries(artifacts: list[AgentArtifact]) -> list[ClaimSummary]:
    rows = []
    for artifact in artifacts:
        for claim in artifact.claims:
            value, kind = _value_text(claim)
            rows.append(
                ClaimSummary(
                    artifact_id=artifact.id,
                    role=artifact.produced_by.actor,
                    claim_id=claim.claim_id,
                    subject=claim.subject,
                    metric=claim.metric,
                    statement=claim.statement,
                    value=value,
                    kind=kind,
                    evidence_ids=claim.evidence_ids,
                )
            )
    return rows


def _allowed(role: str) -> tuple[tuple[str, ...], tuple[str, ...]]:
    profiles = deerflow_profiles()
    if role == "copilot":
        lead = profiles["lead_config"]
        return tuple(lead["skills"]), ("task",)
    agent = profiles["deployment"]["subagents"]["custom_agents"][role]
    return tuple(agent["skills"]), tuple(agent["tools"])


def _baseline(reader, project_id: str, version: int) -> RequirementBaseline:
    for baseline in reader.list(RequirementBaseline, project_id):
        if baseline.version == version:
            return baseline
    raise KeyError("requirement baseline not found")


def _pinned(package: ContextPackage) -> dict:
    return {
        "project_id": package.project_id,
        "role": package.role,
        "brief_id": package.brief_id,
        "baseline_version": package.baseline_version,
        "specified_params": [p.model_dump() for p in package.specified_params],
        "open_params": [p.model_dump() for p in package.open_params],
        "hard_constraints": [c.text for c in package.hard_constraints],
        "unknown_markers": list(package.unknown_markers),
        "evidence_ids": [e.evidence_id for e in package.evidence],
    }


def render_context(package: ContextPackage) -> str:
    """Model-facing text: pinned JSON block first, readable material after it."""
    pinned = json.dumps(_pinned(package), ensure_ascii=False, sort_keys=True)
    lines = [f"MIS context package v{package.package_version} ({package.role})"]
    lines += [PINNED_BEGIN, pinned, PINNED_END]
    if package.goal:
        lines.append(f"Goal: {package.goal}")
    lines += [f"Constraint: {c}" for c in package.constraints]
    lines += [f"Acceptance: {a}" for a in package.acceptance]
    for claim in package.claim_summaries:
        refs = ",".join(claim.evidence_ids) or "-"
        lines.append(
            f"Claim {claim.claim_id} [{claim.role}] {claim.subject} {claim.metric} = "
            f"{claim.value}; evidence {refs}"
        )
    for question in package.questions:
        answer = f" -> {question.answer} ({question.answer_evidence_id})" if question.answer else ""
        lines.append(
            f"Question {question.question_id} [{question.status}] {question.question}{answer}"
        )
    for ref in package.evidence:
        head = f"Evidence {ref.evidence_id} {ref.source_type} {ref.locator}#{ref.page_or_anchor}"
        lines.append(head + (f": {ref.excerpt}" if ref.excerpt else ""))
    return "\n".join(lines)


def _pinned_facts(package: ContextPackage) -> list[str]:
    facts = []
    for constraint in package.hard_constraints:
        facts.append(constraint.requirement_key)
        if constraint.unit:
            facts.append(constraint.unit)
        facts += [_num(v) for v in (constraint.lower, constraint.upper) if v is not None]
        facts += list(constraint.allowed)
    facts += [p.name for p in package.specified_params]
    facts += [p.name for p in package.open_params]
    facts += list(package.unknown_markers)
    facts += [ref.evidence_id for ref in package.evidence]
    return list(dict.fromkeys(facts))


def check_fidelity(package: ContextPackage, text: str) -> tuple[str, ...]:
    """Pinned facts missing from ``text``; empty means nothing pinned was lost."""
    return tuple(fact for fact in _pinned_facts(package) if fact not in text)


def _finish(package: ContextPackage, budget: TokenBudget, used: int, omitted) -> ContextPackage:
    usage = BudgetUsage(
        context_limit=budget.context_limit,
        output_reserve=budget.output_reserve,
        fixed_instructions=budget.fixed_instructions,
        available=budget.available,
        used=used,
    )
    package = package.model_copy(update={"budget": usage, "omitted": tuple(omitted)})
    body = json.dumps(
        package.model_dump(mode="json", exclude={"content_sha256"}),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
    return package.model_copy(update={"content_sha256": digest})


def build_context(
    reader,
    project_id: str,
    agent_profile: Role,
    brief: AgentTaskBrief | None,
    token_budget: TokenBudget,
    *,
    run_id: str | None = None,
) -> ContextPackage:
    """Business facts for one role; other roles' material and projects excluded.

    Specialists see their own brief, the requirements it references, results of
    their own brief and answers to their own questions. The Copilot sees all
    requirements, structured claim summaries and gaps, never raw excerpts.
    Approved memory joins in P4 (Memory Service); ``memory_refs`` is empty now.
    """
    if agent_profile not in ("copilot", *SPECIALISTS):
        raise ValueError("unknown agent profile")
    project = reader.get(InstrumentProject, project_id)
    if brief is not None and brief.project_id != project.id:
        raise PermissionError("brief belongs to another project")
    if agent_profile != "copilot":
        if brief is None or brief.specialist != agent_profile:
            raise PermissionError("specialist context requires its own brief")
        if brief.status in INACTIVE:
            raise ValueError("inactive brief rejected")
    if brief is not None:
        version = brief.baseline_version
    elif project.current_baseline_version is not None:
        version = project.current_baseline_version
    else:
        versions = [b.version for b in reader.list(RequirementBaseline, project_id)]
        if not versions:
            raise KeyError("requirement baseline not found")
        version = max(versions)
    baseline = _baseline(reader, project_id, version)

    briefs = {b.id: b for b in reader.list(AgentTaskBrief, project_id)}
    artifacts = [
        a
        for a in reader.list(AgentArtifact, project_id)
        if a.status not in INACTIVE
        and a.brief_id in briefs
        and briefs[a.brief_id].baseline_version == version
    ]
    questions = [q for q in reader.list(UserQuestion, project_id) if q.status != "cancelled"]
    if agent_profile == "copilot":
        items = baseline.items
        if brief is not None:
            questions = [q for q in questions if q.brief_id in (None, brief.id)]
    else:
        items = tuple(i for i in baseline.items if i.key in brief.requirement_refs)
        artifacts = [a for a in artifacts if a.brief_id == brief.id]
        questions = [q for q in questions if q.brief_id == brief.id]

    summaries = _summaries(artifacts)
    unknown = [f"unknown:{c.claim_id}:{c.metric}" for c in summaries if c.kind == "unknown"]
    if brief is not None:
        unknown += [f"open:{p.name}" for p in brief.open_params]
    if agent_profile == "copilot":
        covered = {c.metric for c in summaries if c.kind == "known"}
        unknown += [f"gap:{i.key}" for i in items if i.metric not in covered]

    evidence_ids = [eid for c in summaries for eid in c.evidence_ids]
    evidence_ids += [q.answer_evidence_id for q in questions if q.answer_evidence_id]
    evidence, omitted = [], []
    for eid in dict.fromkeys(evidence_ids):
        try:
            record = reader.get(Evidence, eid)
        except KeyError:
            omitted.append(f"missing:{eid}")
            continue
        if record.project_id != project_id:
            omitted.append(f"foreign:{eid}")
            continue
        evidence.append(record)

    skills, tools = _allowed(agent_profile)
    package = ContextPackage(
        project_id=project_id,
        run_id=run_id,
        role=agent_profile,
        brief_id=brief.id if brief else None,
        baseline_version=version,
        goal=brief.goal if brief else None,
        constraints=brief.constraints if brief else (),
        acceptance=brief.acceptance if brief else (),
        specified_params=tuple(
            SpecifiedRef(name=p.name, requirement_key=p.requirement_key)
            for p in (brief.specified_params if brief else ())
        ),
        open_params=brief.open_params if brief else (),
        hard_constraints=tuple(_constraint(i) for i in items),
        unknown_markers=tuple(dict.fromkeys(unknown)),
        evidence=tuple(
            EvidenceRef(
                evidence_id=e.id,
                source_type=e.source_type,
                locator=e.locator,
                page_or_anchor=e.page_or_anchor,
            )
            for e in evidence
        ),
        claim_summaries=tuple(summaries),
        questions=tuple(
            QuestionRef(
                question_id=q.id,
                question=q.question,
                status=q.status,
                answer=q.answer,
                answer_evidence_id=q.answer_evidence_id,
            )
            for q in questions
        ),
        allowed_skills=skills,
        allowed_tools=tools,
        budget=BudgetUsage(
            context_limit=token_budget.context_limit,
            output_reserve=token_budget.output_reserve,
            fixed_instructions=token_budget.fixed_instructions,
            available=token_budget.available,
            used=0,
        ),
    )
    used = estimate_tokens(render_context(package))
    if used > token_budget.available:
        raise ContextBudgetError(used, token_budget.available)
    if agent_profile == "copilot":
        # The Copilot gets references only, never raw source excerpts.
        return _finish(package, token_budget, used, omitted)
    refs = list(package.evidence)
    for index, record in enumerate(evidence):
        excerpt = record.excerpt[:MAX_EXCERPT_CHARS]
        trial = (
            refs[:index] + [refs[index].model_copy(update={"excerpt": excerpt})] + refs[index + 1 :]
        )
        candidate = package.model_copy(update={"evidence": tuple(trial)})
        cost = estimate_tokens(render_context(candidate))
        if cost <= token_budget.available:
            refs, package, used = trial, candidate, cost
        else:
            omitted.append(f"excerpt:{record.id}")
    return _finish(package, token_budget, used, omitted)
