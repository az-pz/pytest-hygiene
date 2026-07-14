"""``sys.path`` auditor.

Detects entries a test adds to or removes from ``sys.path`` without restoring
it. A leftover path entry can shadow modules for later tests (import the wrong
package), and a removed entry can make previously-importable modules vanish.
"""

from __future__ import annotations

import sys
from collections import Counter
from typing import List

from .base import LEAK, Auditor, Leak


class SysPathAuditor(Auditor):
    """Audit ``sys.path`` for entries added or removed by a test."""

    name = "syspath"

    def capture(self) -> List[str]:
        return list(sys.path)

    def diff(self, before: List[str], after: List[str]) -> List[Leak]:
        leaks: List[Leak] = []
        before_counts = Counter(before)
        after_counts = Counter(after)
        added = after_counts - before_counts
        removed = before_counts - after_counts
        for entry in sorted(added):
            leaks.append(
                Leak("syspath", f"added sys.path entry {entry!r}", LEAK, detail=entry)
            )
        for entry in sorted(removed):
            leaks.append(
                Leak("syspath", f"removed sys.path entry {entry!r}", LEAK, detail=entry)
            )
        return leaks
