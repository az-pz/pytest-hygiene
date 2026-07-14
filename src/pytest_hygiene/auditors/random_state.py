"""Global random-state auditor.

Detects a test that consumes the process-global random number generator
(``random.random()`` and friends) without reseeding. This is a determinism
smell: a later test that relies on a fixed global seed will observe different
numbers depending on what ran before it, producing flaky, order-dependent
behaviour. Because it is a smell rather than a hard isolation break, it is
reported as a ``warning`` (shown only in verbose mode).

If ``numpy`` is in use (already imported), the global ``numpy.random`` state is
audited too. numpy is strictly optional: this auditor never imports it itself
(so it adds no dependency and no startup cost); it simply inspects the module
via :data:`sys.modules` when the test suite has imported it.
"""

from __future__ import annotations

import random
import sys
from typing import Any, Dict, List

from .base import WARNING, Auditor, Leak


def _numpy_state_equal(numpy_module: Any, before: Any, after: Any) -> bool:
    if before is None or after is None:
        return before is after
    try:
        return bool(
            before[0] == after[0]
            and numpy_module.array_equal(before[1], after[1])
            and before[2] == after[2]
            and before[3] == after[3]
            and before[4] == after[4]
        )
    except Exception:  # pragma: no cover - defensive
        return before is after


class RandomStateAuditor(Auditor):
    """Audit the stdlib (and, if imported, numpy) global RNG state."""

    name = "random"

    def capture(self) -> Dict[str, Any]:
        state: Dict[str, Any] = {"stdlib": random.getstate()}
        numpy_module = sys.modules.get("numpy")
        if numpy_module is not None:
            try:
                state["numpy"] = numpy_module.random.get_state()
            except Exception:  # pragma: no cover - defensive
                pass
        return state

    def diff(self, before: Dict[str, Any], after: Dict[str, Any]) -> List[Leak]:
        leaks: List[Leak] = []
        if before.get("stdlib") != after.get("stdlib"):
            leaks.append(
                Leak(
                    "random",
                    "global random state advanced "
                    "(test consumed random.*; determinism smell)",
                    WARNING,
                )
            )
        # Only compare numpy state when both snapshots have it; a test that is
        # merely the first to import numpy should not be flagged.
        if "numpy" in before and "numpy" in after:
            numpy_module = sys.modules.get("numpy")
            if numpy_module is not None and not _numpy_state_equal(
                numpy_module, before["numpy"], after["numpy"]
            ):
                leaks.append(
                    Leak(
                        "random",
                        "numpy.random global state advanced "
                        "(test consumed numpy.random.*; determinism smell)",
                        WARNING,
                    )
                )
        return leaks

