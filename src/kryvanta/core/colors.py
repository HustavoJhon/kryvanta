"""Chromatic pattern analysis.

Representation
--------------
A cord's color symbol is its verbatim ``FULL_COLOR`` string. Two cords share a
color only if their strings are identical. We never sort codes, never split a
compound expression such as ``AB:W`` into separate colors, and never merge
``AB:W`` (one compound expression) with ``AB | W`` (two intervals).

``parse_color`` exposes structure (intervals, base codes, operators) for
descriptive features only; the operator *meaning* is not interpreted.

Measures (per sequence of symbols ``s_1..s_n``, ignoring ``None``):

* Shannon entropy ``H = -Σ p_k log2 p_k`` and normalized ``H / log2(K)``.
* Runs: maximal blocks of identical consecutive symbols. ``mean_run = n / runs``.
* Period score for period ``p``: ``P(p) = #{i : s_i = s_{i+p}} / (n - p)``,
  computed over pairs where both symbols are present.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

# Operators observed in FULL_COLOR codes. Space is kept inside expressions
# (e.g. "DB :W") as an observed variant; it is not normalized away.
OPERATORS = frozenset(":-*%_ ")
_TOKEN = re.compile(r"[A-Za-z0-9]+")
INTERVAL_SEP = "|"


@dataclass(frozen=True)
class ParsedColor:
    raw: str
    intervals: tuple[str, ...]  # expressions in interval order, verbatim (trimmed at "|")
    base_codes: tuple[str, ...]  # alphanumeric codes in order of appearance (with repeats)
    operators: tuple[str, ...]  # operator characters in order of appearance

    @property
    def is_compound(self) -> bool:
        """At least one interval combines several codes with an operator."""
        return any(len(_TOKEN.findall(e)) > 1 for e in self.intervals)

    @property
    def is_multi_interval(self) -> bool:
        return len(self.intervals) > 1


def parse_color(raw: str) -> ParsedColor:
    intervals = tuple(part.strip() for part in raw.split(INTERVAL_SEP))
    base = tuple(tok for e in intervals for tok in _TOKEN.findall(e))
    ops = tuple(ch for e in intervals for ch in e if ch in OPERATORS)
    return ParsedColor(raw=raw, intervals=intervals, base_codes=base, operators=ops)


def entropy(symbols: Sequence[str | None]) -> tuple[float, float]:
    """Return (entropy in bits, normalized entropy in [0, 1])."""
    present = [s for s in symbols if s is not None]
    if not present:
        return 0.0, 0.0
    counts = Counter(present)
    n = len(present)
    h = -sum((c / n) * math.log2(c / n) for c in counts.values())
    k = len(counts)
    return h, (h / math.log2(k) if k > 1 else 0.0)


def runs(symbols: Sequence[str | None]) -> list[tuple[str | None, int]]:
    """Maximal runs of identical consecutive symbols (None breaks nothing; it is a symbol)."""
    out: list[tuple[str | None, int]] = []
    for s in symbols:
        if out and out[-1][0] == s:
            out[-1] = (s, out[-1][1] + 1)
        else:
            out.append((s, 1))
    return out


def period_score(symbols: Sequence[str | None], p: int) -> tuple[float, int]:
    """Fraction of comparable pairs (i, i+p) with identical symbols, and pair count."""
    pairs = [
        (a, b)
        for a, b in zip(symbols, symbols[p:], strict=False)
        if a is not None and b is not None
    ]
    if not pairs:
        return 0.0, 0
    return sum(a == b for a, b in pairs) / len(pairs), len(pairs)


@dataclass(frozen=True)
class PeriodicityResult:
    period: int
    score: float
    pairs: int


def best_period(
    symbols: Sequence[str | None], max_period: int = 12, min_pairs: int = 6
) -> PeriodicityResult | None:
    """Period with the highest ``P(p)``, excluding trivial p where the sequence is constant.

    Returns None when no period has enough comparable pairs or the sequence
    has a single distinct symbol (any period would score 1).
    """
    distinct = {s for s in symbols if s is not None}
    if len(distinct) < 2:
        return None
    best: PeriodicityResult | None = None
    for p in range(2, max_period + 1):
        score, n = period_score(symbols, p)
        if n < min_pairs:
            break
        if best is None or score > best.score + 1e-12:
            best = PeriodicityResult(p, score, n)
    return best


@dataclass(frozen=True)
class ColorProfile:
    n_present: int
    n_distinct: int
    entropy_bits: float
    entropy_norm: float
    n_runs: int
    mean_run: float
    compound_share: float
    multi_interval_share: float
    top: tuple[tuple[str, int], ...]


def color_profile(symbols: Sequence[str | None], top_k: int = 5) -> ColorProfile:
    present = [s for s in symbols if s is not None]
    counts = Counter(present)
    h, hn = entropy(symbols)
    r = runs(present)
    parsed = [parse_color(s) for s in present]
    n = len(present)
    return ColorProfile(
        n_present=n,
        n_distinct=len(counts),
        entropy_bits=h,
        entropy_norm=hn,
        n_runs=len(r),
        mean_run=(n / len(r)) if r else 0.0,
        compound_share=(sum(p.is_compound for p in parsed) / n) if n else 0.0,
        multi_interval_share=(sum(p.is_multi_interval for p in parsed) / n) if n else 0.0,
        top=tuple(counts.most_common(top_k)),
    )
