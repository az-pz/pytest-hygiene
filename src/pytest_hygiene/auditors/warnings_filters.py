"""``warnings.filters`` auditor.

Detects a test that mutates the global warnings filter list (e.g. calls
``warnings.simplefilter("ignore")`` or ``warnings.filterwarnings(...)`` outside
a ``catch_warnings`` block) without restoring it. Leaked filters silently
suppress or promote warnings in later tests.

Filters contain compiled regex objects, which compare by identity; to avoid
false positives from equivalent-but-recompiled filters, both snapshots are
normalised (patterns rendered to their source strings, categories to their
names) before comparison.
"""

from __future__ import annotations

import warnings
from typing import Any, List, Tuple

from .base import LEAK, Auditor, Leak

_NormFilter = Tuple[Any, Any, Any, Any, Any]


def _normalize(filters: List[tuple]) -> List[_NormFilter]:
    norm: List[_NormFilter] = []
    for filt in filters:
        try:
            action, message, category, module, lineno = filt
        except (ValueError, TypeError):
            norm.append(tuple(filt))  # type: ignore[arg-type]
            continue
        norm.append(
            (
                action,
                getattr(message, "pattern", message),
                getattr(category, "__name__", repr(category)),
                getattr(module, "pattern", module),
                lineno,
            )
        )
    return norm


class WarningsFilterAuditor(Auditor):
    """Audit ``warnings.filters`` for unrestored changes."""

    name = "warnings"

    def capture(self) -> List[tuple]:
        return list(warnings.filters)

    def diff(self, before: List[tuple], after: List[tuple]) -> List[Leak]:
        before_norm = _normalize(before)
        after_norm = _normalize(after)
        if before_norm == after_norm:
            return []
        added = [f for f in after_norm if f not in before_norm]
        removed = [f for f in before_norm if f not in after_norm]
        parts = []
        if added:
            parts.append(f"+{len(added)}")
        if removed:
            parts.append(f"-{len(removed)}")
        summary = ", ".join(parts) if parts else "reordered"
        return [
            Leak(
                "warnings",
                f"modified warnings.filters ({summary} filter(s))",
                LEAK,
                detail={"added": added, "removed": removed},
            )
        ]
