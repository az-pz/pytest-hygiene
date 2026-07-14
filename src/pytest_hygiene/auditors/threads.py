"""Thread auditor.

Detects threads a test starts that are still alive when the test's teardown
finishes. Non-daemon threads are a genuine ``leak`` -- they keep running into
later tests and can even hang interpreter shutdown -- while lingering daemon
threads are reported as a softer ``warning``.

Threads are keyed by their ``ident``. Idents can in principle be recycled after
a thread dies, so a thread that both starts and stops within one test and whose
ident is immediately reused is an accepted blind spot for v1.
"""

from __future__ import annotations

import threading
from typing import Dict, List

from .base import LEAK, WARNING, Auditor, Leak


class ThreadsAuditor(Auditor):
    """Audit ``threading.enumerate()`` for threads left running by a test."""

    name = "threads"

    def capture(self) -> Dict[int, Dict[str, object]]:
        snapshot: Dict[int, Dict[str, object]] = {}
        for thread in threading.enumerate():
            ident = thread.ident
            if ident is None:
                continue
            snapshot[ident] = {
                "name": thread.name,
                "daemon": thread.daemon,
                "alive": thread.is_alive(),
            }
        return snapshot

    def diff(
        self,
        before: Dict[int, Dict[str, object]],
        after: Dict[int, Dict[str, object]],
    ) -> List[Leak]:
        leaks: List[Leak] = []
        new_idents = set(after) - set(before)
        for ident in sorted(new_idents):
            info = after[ident]
            if not info["alive"]:
                continue  # started and finished within the test -- fine.
            name = info["name"]
            if info["daemon"]:
                leaks.append(
                    Leak(
                        "threads",
                        f"daemon thread {name!r} still alive after test",
                        WARNING,
                        detail=name,
                    )
                )
            else:
                leaks.append(
                    Leak(
                        "threads",
                        f"non-daemon thread {name!r} still alive after test",
                        LEAK,
                        detail=name,
                    )
                )
        return leaks
