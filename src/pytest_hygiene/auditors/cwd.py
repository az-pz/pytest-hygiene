"""Current-working-directory auditor.

Detects a test that changes the process working directory (``os.chdir``) and
does not restore it. A shifted CWD makes later tests that use relative paths
fail or read the wrong files, and the failure surfaces far from its cause.
"""

from __future__ import annotations

import os
from typing import List, Optional

from .base import LEAK, Auditor, Leak


class CwdAuditor(Auditor):
    """Audit ``os.getcwd()`` for an unrestored working-directory change."""

    name = "cwd"

    def capture(self) -> Optional[str]:
        try:
            return os.getcwd()
        except OSError:
            # The CWD can be deleted out from under the process (a leak in its
            # own right, but getcwd() then raises). Represent it as unknown.
            return None

    def diff(self, before: Optional[str], after: Optional[str]) -> List[Leak]:
        if before == after:
            return []
        return [
            Leak(
                "cwd",
                f"changed working directory: {before!r} -> {after!r}",
                LEAK,
                detail=after,
            )
        ]
