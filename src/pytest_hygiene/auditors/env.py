"""Environment-variable auditor.

Detects environment variables that a test sets, removes, or changes without
restoring them. Leaked env vars are a classic source of order-dependent
failures: one test sets ``HTTP_PROXY`` (or an app-specific flag) and a later
test silently changes behaviour because the variable is still set.
"""

from __future__ import annotations

import os
from typing import Dict, List

from .base import LEAK, Auditor, Leak

#: Keys that pytest itself manages during a test; not real leaks.
_IGNORED = frozenset({"PYTEST_CURRENT_TEST"})


class EnvVarsAuditor(Auditor):
    """Audit ``os.environ`` for keys added, removed, or changed by a test."""

    name = "env"

    def capture(self) -> Dict[str, str]:
        return {k: v for k, v in os.environ.items() if k not in _IGNORED}

    def diff(self, before: Dict[str, str], after: Dict[str, str]) -> List[Leak]:
        leaks: List[Leak] = []
        before_keys = set(before)
        after_keys = set(after)
        for key in sorted(after_keys - before_keys):
            leaks.append(
                Leak("env", f"set env var {key!r}={after[key]!r}", LEAK, detail=key)
            )
        for key in sorted(before_keys - after_keys):
            leaks.append(
                Leak("env", f"deleted env var {key!r}", LEAK, detail=key)
            )
        for key in sorted(before_keys & after_keys):
            if before[key] != after[key]:
                leaks.append(
                    Leak(
                        "env",
                        f"changed env var {key!r}: {before[key]!r} -> {after[key]!r}",
                        LEAK,
                        detail=key,
                    )
                )
        return leaks
