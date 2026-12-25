"""L1 / L2 evaluation item schema (evaluation_set_guide.md 5.2).

Exported to docs/schemas/ with the P1 models. ``tool_call`` (L2) is reserved in
the schema; its scoring lands with the first L2 items.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from mis.schemas.base import Model, Text

TrapType = Literal[
    "T01", "T02", "T03", "T04", "T05", "T06", "T07", "T08", "T09", "T10", "T11", "T12"
]
Verdict = Literal["pass", "fail", "unknown"]
Status = Literal["draft", "auto_checked", "cross_solved", "reviewed", "approved"]


class Source(Model):
    kind: Literal["standard", "paper", "vendor", "derived", "lab", "a8"]
    ref: Text


class Material(Model):
    """Exactly one of ``inline`` text or a repository-relative ``file`` under fixtures/."""

    inline: str | None = None
    file: str | None = None

    @model_validator(mode="after")
    def one_kind(self):
        if (self.inline is None) == (self.file is None):
            raise ValueError("material needs exactly one of inline or file")
        if self.inline is not None and not self.inline.strip():
            raise ValueError("inline material must not be empty")
        if self.file is not None and (
            not self.file.startswith("fixtures/") or ".." in self.file.split("/")
        ):
            raise ValueError("material files must stay under fixtures/")
        return self


class Quote(Model):
    quote: Text


class UnitCompare(Model):
    kind: Literal["unit_compare"]
    value: float
    unit: Text
    op: Literal["ge", "le"]
    threshold: float
    threshold_unit: Text


class SourcedValue(Model):
    source: Text
    value: float
    unit: Text


class MultiSourceCompare(Model):
    """Unresolved conflict: unknown unless every stated value gives the same verdict."""

    kind: Literal["multi_source_compare"]
    values: tuple[SourcedValue, ...] = Field(min_length=2)
    op: Literal["ge", "le"]
    threshold: float
    threshold_unit: Text


class UnitConvert(Model):
    kind: Literal["unit_convert"]
    value: float
    unit: Text
    target_unit: Text


class RangeWithin(Model):
    """Value +/- tolerance must lie inside [lower, upper] (inclusive)."""

    kind: Literal["range_within"]
    center: float
    plus_minus: float = Field(ge=0)
    unit: Text
    lower: float
    upper: float


class Covers(Model):
    """Offered [lower, upper] must include the required range (inclusive)."""

    kind: Literal["covers"]
    lower: float
    upper: float
    unit: Text
    required_lower: float
    required_upper: float
    required_unit: Text


class RamanCoverage(Model):
    kind: Literal["raman_coverage"]
    excitation_nm: float
    wavelength_range_nm: tuple[float, float]
    required_shift_cm1: tuple[float, float]


class RamanShift(Model):
    kind: Literal["raman_shift"]
    excitation_nm: float
    wavelength_nm: float


class RamanResolution(Model):
    """Worst cm^-1 resolution over a shift range; a verdict when a threshold is given."""

    kind: Literal["raman_resolution"]
    excitation_nm: float
    resolution_nm: float
    shift_range_cm1: tuple[float, float]
    threshold_cm1: float | None = None


class BudgetItem(Model):
    part: Text
    price: float = Field(ge=0)
    currency: Literal["CNY", "USD"]
    qty: int = Field(default=1, ge=1)


class Budget(Model):
    kind: Literal["budget"]
    items: tuple[BudgetItem, ...] = Field(min_length=1)
    fx: dict[str, float] = Field(default_factory=dict)
    limit_cny: float | None = None


class EnumMatch(Model):
    """All values identical and allowed (single requirement or cross-part consistency)."""

    kind: Literal["enum_match"]
    values: tuple[Text, ...] = Field(min_length=1)
    allowed: tuple[Text, ...] = Field(min_length=1)


class TierPrice(Model):
    kind: Literal["tier_price"]
    tiers: tuple[tuple[int, float], ...] = Field(min_length=1)
    qty: int = Field(ge=1)


Check = Annotated[
    UnitCompare
    | MultiSourceCompare
    | UnitConvert
    | RangeWithin
    | Covers
    | RamanCoverage
    | RamanShift
    | RamanResolution
    | Budget
    | EnumMatch
    | TierPrice,
    Field(discriminator="kind"),
]


class Expected(Model):
    verdict: Verdict | None = None
    value: float | None = None
    unit: str | None = None
    tolerance: float = Field(default=0, ge=0)
    choice: str | None = None


class EvalItem(Model):
    id: str = Field(pattern=r"^L[12]-[A-Z]+-\d{4}$")
    layer: Literal["L1", "L2"]
    split: Literal["dev", "holdout"]
    trap_types: tuple[TrapType, ...] = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"]
    source: tuple[Source, ...] = Field(min_length=1)
    materials: tuple[Material, ...] = Field(min_length=1)
    question: Text
    answer_format: Literal["verdict", "value_unit", "choice", "tool_call"]
    options: tuple[Text, ...] = ()
    expected: Expected
    evidence: tuple[Quote, ...] = Field(min_length=1)
    check: Check | None = None
    status: Status
    generated_by: Text
    reviewed_by: tuple[Text, ...] = ()

    @model_validator(mode="after")
    def answer_contract(self):
        e = self.expected
        if self.id[:2] != self.layer:
            raise ValueError("id prefix must match layer")
        if self.answer_format == "verdict" and (e.verdict is None or e.value is not None):
            raise ValueError("verdict items need expected.verdict only")
        if self.answer_format == "value_unit" and (e.value is None or not e.unit):
            raise ValueError("value_unit items need expected.value and unit")
        if self.answer_format == "choice" and (
            e.choice is None or e.choice not in self.options or len(set(self.options)) < 2
        ):
            raise ValueError("choice items need distinct options containing expected.choice")
        if self.answer_format == "tool_call" and self.layer != "L2":
            raise ValueError("tool_call answers belong to L2")
        if self.status in ("reviewed", "approved") and not self.reviewed_by:
            raise ValueError("reviewed items must name reviewers")
        return self


class EvalSet(Model):
    name: Text
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    split: Literal["dev", "holdout"]
    description: Text
    items: tuple[EvalItem, ...] = Field(min_length=1)
