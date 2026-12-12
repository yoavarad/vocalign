"""Keep a line's top candidates (ydk:req:picker/top-candidates)."""

from collections.abc import Sequence

from vocalign.picker.candidate import Candidate

_LAST = 10**9


def _order(c: Candidate) -> tuple[tuple[int, int, int, float], int, int]:
    draft = _LAST if c.draft_index is None else c.draft_index
    attempt = _LAST if c.attempt is None else c.attempt
    return c.score.rank_key, draft, attempt


def rank(candidates: Sequence[Candidate], keep: int = 5) -> list[Candidate]:
    """Order by rank key, then draft index, then repair attempt.

    Exact text duplicates keep the best one; the first `keep` are returned.
    """
    seen: set[str] = set()
    kept: list[Candidate] = []
    for candidate in sorted(candidates, key=_order):
        if candidate.hebrew not in seen:
            seen.add(candidate.hebrew)
            kept.append(candidate)
    return kept[:keep]
