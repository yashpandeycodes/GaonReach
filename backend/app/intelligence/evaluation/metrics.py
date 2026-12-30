"""Pure-Python evaluation metrics helpers (precision, recall, F1)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class BinaryCounts:
    """True positive, false positive, and false negative counts."""

    tp: int = 0
    fp: int = 0
    fn: int = 0

    def precision(self) -> float | None:
        denom = self.tp + self.fp
        return self.tp / denom if denom > 0 else None

    def recall(self) -> float | None:
        denom = self.tp + self.fn
        return self.tp / denom if denom > 0 else None

    def f1(self) -> float | None:
        p = self.precision()
        r = self.recall()
        if p is None or r is None or (p + r) == 0:
            return None
        return 2.0 * p * r / (p + r)


def compute_multilabel_counts(
    gold_sets: Iterable[set[str]],
    pred_sets: Iterable[set[str]],
) -> BinaryCounts:
    """Compute micro-averaged TP/FP/FN across multi-label predictions."""
    tp = 0
    fp = 0
    fn = 0
    for gold, pred in zip(gold_sets, pred_sets):
        tp += len(gold & pred)
        fp += len(pred - gold)
        fn += len(gold - pred)
    return BinaryCounts(tp=tp, fp=fp, fn=fn)
