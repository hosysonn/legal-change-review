"""Binary relevance metrics. Empty relevance sets are undefined, not perfect hits."""
from __future__ import annotations

import math


def _top(ranking: list[str], k: int) -> list[str]:
    if k < 1:
        raise ValueError("k phải > 0")
    if len(ranking) != len(set(ranking)):
        raise ValueError("Ranking có ID trùng")
    return ranking[:k]


def recall_at_k(ranking: list[str], relevant: set[str], k: int) -> float | None:
    top = _top(ranking, k)
    return len(set(top) & relevant) / len(relevant) if relevant else None


def reciprocal_rank_at_k(ranking: list[str], relevant: set[str], k: int) -> float | None:
    top = _top(ranking, k)
    if not relevant:
        return None
    return next((1 / rank for rank, key in enumerate(top, 1) if key in relevant), 0.0)


def ndcg_at_k(ranking: list[str], relevant: set[str], k: int) -> float | None:
    top = _top(ranking, k)
    if not relevant:
        return None
    dcg = sum(1 / math.log2(rank + 1) for rank, key in enumerate(top, 1) if key in relevant)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(k, len(relevant)) + 1))
    return dcg / ideal


def metrics_at_k(ranking: list[str], relevant: set[str], k: int) -> dict:
    return {f"Recall@{k}": recall_at_k(ranking, relevant, k),
            f"MRR@{k}": reciprocal_rank_at_k(ranking, relevant, k),
            f"nDCG@{k}": ndcg_at_k(ranking, relevant, k)}
