"""Explainable ranking of records against a reference model.

For each eligible record:

    score    = Σ_k w_k s_k / Σ_k w_k          over computable expectations k
    coverage = Σ_k w_k / Σ_all w               (share of evidence available)
    adjusted = score × coverage                (ranking key; penalizes missing data)

The summation expectation carries a Monte Carlo p-value per record; p-values
are corrected across all eligible records with Benjamini-Hochberg (``q``).
``percentile`` is the share of eligible records with a lower adjusted score.

What the ranking means: how closely a record's *measured structure* matches
the model's expectations. It is not evidence that the record is the document
the model describes, and it never constitutes a decipherment.
"""

from __future__ import annotations

from collections.abc import Iterable

from pydantic import BaseModel

from kryvanta.core.model import KhipuRecord
from kryvanta.core.reference import (
    ExpectationScore,
    ReferenceModel,
    ScoringContext,
    score_expectation,
)
from kryvanta.core.stats import benjamini_hochberg

DISCLAIMER = (
    "El ranking mide la similitud estructural con las expectativas de un modelo "
    "hipotético. No identifica ni descifra ningún quipu."
)


class ComponentResult(BaseModel):
    id: str
    label: str
    weight: float
    score: float | None
    contribution: float | None
    observed: dict[str, float | int | str | None]
    p_value: float | None = None
    q_value: float | None = None
    verification: str
    source: str


class Candidate(BaseModel):
    kh: str
    qu: str
    alias: str | None
    provenance: str | None
    rank: int = 0
    score: float
    coverage: float
    adjusted: float
    percentile: float = 0.0
    components: list[ComponentResult]
    caveats: list[str]
    explanation: list[str]


class Ineligible(BaseModel):
    kh: str
    reasons: list[str]


class Excluded(BaseModel):
    kh: str
    qu: str
    code: str
    reason: str
    source: str


class RankingResult(BaseModel):
    model_id: str
    model_version: str
    model_status: str
    n_resamples: int
    seed: int
    disclaimer: str = DISCLAIMER
    candidates: list[Candidate]
    ineligible: list[Ineligible]
    excluded: list[Excluded] = []
    unresolved_exclusions: list[str] = []


def eligibility_reasons(record: KhipuRecord, model: ReferenceModel) -> list[str]:
    reasons = []
    if record.n < model.eligibility.min_cords:
        reasons.append(f"{record.n} cuerdas < mínimo {model.eligibility.min_cords}")
    if record.value_completeness < model.eligibility.min_value_completeness:
        reasons.append(
            f"valores completos {record.value_completeness:.0%} < "
            f"{model.eligibility.min_value_completeness:.0%}"
        )
    return reasons


def _caveats(record: KhipuRecord, coverage: float) -> list[str]:
    out = []
    if record.value_completeness < 1:
        out.append(
            f"{1 - record.value_completeness:.0%} de cuerdas sin valor completo (no imputado)."
        )
    if record.duplicate_ordinals:
        out.append(f"{record.duplicate_ordinals} ordinales repetidos en la secuencia.")
    if record.ordinal_gaps:
        out.append(f"{record.ordinal_gaps} huecos en los ordinales.")
    if record.n_incidents:
        out.append(f"{record.n_incidents} cuerdas con incidencias técnicas.")
    if not record.groups:
        out.append("Sin grupos validados: las expectativas de agrupación son poco informativas.")
    if coverage < 1:
        out.append(f"Sólo {coverage:.0%} del peso del modelo es computable para este registro.")
    return out


def _explain(components: list[ComponentResult]) -> list[str]:
    lines = []
    ranked = sorted(
        (c for c in components if c.contribution is not None),
        key=lambda c: -(c.contribution or 0),
    )
    for c in ranked:
        obs = ", ".join(f"{k}={_fmt(v)}" for k, v in c.observed.items() if v is not None)
        sig = ""
        if c.p_value is not None:
            sig = f"; p={_fmt_p(c.p_value)}" + (
                f", q={_fmt_p(c.q_value)}" if c.q_value is not None else ""
            )
        flag = {
            "unverified": " [parámetro sin verificar]",
            "interpretation": " [interpretación]",
        }.get(c.verification, "")
        lines.append(
            f"{c.label}: puntuación {c.score:.2f} × peso {c.weight:.2f} "
            f"= {c.contribution:.3f} ({obs}{sig}){flag}"
        )
    missing = [c.label for c in components if c.score is None]
    if missing:
        lines.append("No computable: " + ", ".join(missing) + ".")
    return lines


def _fmt_p(p: float) -> str:
    """Small p-values stay visible (2e-04), never rounded to 0.000."""
    return f"{p:.1e}" if p < 0.001 else f"{p:.3f}"


def _fmt(v: float | int | str | None) -> str:
    if isinstance(v, float):
        return f"{v:.3g}"
    return str(v)


def rank_records(
    records: Iterable[KhipuRecord],
    model: ReferenceModel,
    n_resamples: int = 199,
    seed: int = 0,
) -> RankingResult:
    records = list(records)
    total_weight = sum(e.weight for e in model.expectations)
    candidates: list[Candidate] = []
    ineligible: list[Ineligible] = []
    excluded: list[Excluded] = []
    ctx = ScoringContext.from_records(records)
    by_code = {x.code.upper(): x for x in model.exclusions}
    matched_codes: set[str] = set()
    for record in records:
        hit = next(
            (by_code[c] for c in (record.qu.upper(), record.kh.upper()) if c in by_code),
            None,
        )
        if hit is not None:
            matched_codes.add(hit.code.upper())
            excluded.append(
                Excluded(
                    kh=record.kh, qu=record.qu, code=hit.code, reason=hit.reason, source=hit.source
                )
            )
            continue
        reasons = eligibility_reasons(record, model)
        if reasons:
            ineligible.append(Ineligible(kh=record.kh, reasons=reasons))
            continue
        comps: list[ComponentResult] = []
        for e in model.expectations:
            es: ExpectationScore = score_expectation(e, record, n_resamples, seed, model, ctx)
            comps.append(
                ComponentResult(
                    id=e.id,
                    label=e.label,
                    weight=e.weight / total_weight,
                    score=es.score,
                    contribution=None if es.score is None else es.score * e.weight / total_weight,
                    observed=es.observed,
                    p_value=es.p_value,
                    verification=e.verification,
                    source=e.source,
                )
            )
        avail = [c for c in comps if c.score is not None]
        coverage = sum(c.weight for c in avail)
        score = sum(c.contribution or 0 for c in avail) / coverage if coverage else 0.0
        candidates.append(
            Candidate(
                kh=record.kh,
                qu=record.qu,
                alias=record.alias,
                provenance=record.provenance,
                score=score,
                coverage=coverage,
                adjusted=score * coverage,
                components=comps,
                caveats=_caveats(record, coverage),
                explanation=[],
            )
        )

    # FDR across records, per component with p-values
    for cid in {c.id for cand in candidates for c in cand.components if c.p_value is not None}:
        refs = [
            c
            for cand in candidates
            for c in cand.components
            if c.id == cid and c.p_value is not None
        ]
        for c, q in zip(refs, benjamini_hochberg([c.p_value or 1.0 for c in refs]), strict=True):
            c.q_value = q

    candidates.sort(key=lambda c: (-c.adjusted, c.kh))
    n = len(candidates)
    for i, cand in enumerate(candidates):
        cand.rank = i + 1
        lower = sum(1 for o in candidates if o.adjusted < cand.adjusted)
        cand.percentile = lower / n if n else 0.0
        cand.explanation = _explain(cand.components)
    return RankingResult(
        model_id=model.id,
        model_version=model.version,
        model_status=model.status,
        n_resamples=n_resamples,
        seed=seed,
        candidates=candidates,
        ineligible=ineligible,
        excluded=excluded,
        unresolved_exclusions=[
            x.code for x in model.exclusions if x.code.upper() not in matched_codes
        ],
    )
