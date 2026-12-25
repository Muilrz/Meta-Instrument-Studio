"""Recompute an item's ``check`` with MIS unit code (guide 6.1: code first)."""

from __future__ import annotations

from dataclasses import dataclass

from mis.evals.schema import (
    Budget,
    Covers,
    EnumMatch,
    MultiSourceCompare,
    RamanCoverage,
    RamanResolution,
    RamanShift,
    RangeWithin,
    TierPrice,
    UnitCompare,
    UnitConvert,
)
from mis.units import convert
from mis.units.raman import resolution_nm_to_cm1, shift_cm1, wavelength_at_shift_nm


@dataclass(frozen=True)
class CheckOutcome:
    verdict: str | None = None
    value: float | None = None


def _verdict(ok: bool) -> str:
    return "pass" if ok else "fail"


def _meets(value: float, op: str, threshold: float) -> bool:
    return value >= threshold if op == "ge" else value <= threshold


def evaluate_check(check) -> CheckOutcome:
    if isinstance(check, UnitCompare):
        value = convert(check.value, check.unit, check.threshold_unit)
        return CheckOutcome(_verdict(_meets(value, check.op, check.threshold)), value)
    if isinstance(check, MultiSourceCompare):
        results = {
            _meets(convert(v.value, v.unit, check.threshold_unit), check.op, check.threshold)
            for v in check.values
        }
        return CheckOutcome(_verdict(results.pop()) if len(results) == 1 else "unknown")
    if isinstance(check, UnitConvert):
        return CheckOutcome(value=convert(check.value, check.unit, check.target_unit))
    if isinstance(check, RangeWithin):
        low, high = check.center - check.plus_minus, check.center + check.plus_minus
        return CheckOutcome(_verdict(check.lower <= low and high <= check.upper))
    if isinstance(check, Covers):
        low = convert(check.lower, check.unit, check.required_unit)
        high = convert(check.upper, check.unit, check.required_unit)
        return CheckOutcome(_verdict(low <= check.required_lower and high >= check.required_upper))
    if isinstance(check, RamanCoverage):
        w_low, w_high = check.wavelength_range_nm
        need_low, need_high = check.required_shift_cm1
        ok = (
            shift_cm1(check.excitation_nm, w_low) <= need_low
            and shift_cm1(check.excitation_nm, w_high) >= need_high
        )
        return CheckOutcome(_verdict(ok))
    if isinstance(check, RamanShift):
        return CheckOutcome(value=shift_cm1(check.excitation_nm, check.wavelength_nm))
    if isinstance(check, RamanResolution):
        worst = max(
            resolution_nm_to_cm1(
                check.resolution_nm, wavelength_at_shift_nm(check.excitation_nm, s)
            )
            for s in check.shift_range_cm1
        )
        verdict = None if check.threshold_cm1 is None else _verdict(worst <= check.threshold_cm1)
        return CheckOutcome(verdict, worst)
    if isinstance(check, Budget):
        total = 0.0
        for item in check.items:
            rate = 1.0 if item.currency == "CNY" else check.fx[f"{item.currency}_CNY"]
            total += item.price * item.qty * rate
        total = round(total, 6)
        verdict = None if check.limit_cny is None else _verdict(total <= check.limit_cny)
        return CheckOutcome(verdict, total)
    if isinstance(check, EnumMatch):
        ok = len(set(check.values)) == 1 and check.values[0] in check.allowed
        return CheckOutcome(_verdict(ok))
    if isinstance(check, TierPrice):
        eligible = [price for min_qty, price in check.tiers if check.qty >= min_qty]
        if not eligible:
            raise ValueError("quantity below the first price tier")
        best_tier = max((t for t in check.tiers if check.qty >= t[0]), key=lambda t: t[0])
        return CheckOutcome(value=best_tier[1])
    raise ValueError(f"unsupported check: {type(check).__name__}")
