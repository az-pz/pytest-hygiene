"""``unittest.mock`` patch auditor.

Detects patches that a test *starts* (``patch(...).start()``,
``patch.object(...).start()``, ``patch.dict(...).start()``) but never *stops*.
A started-but-unstopped patch keeps the target mocked for every later test,
which is a classic cause of order-dependent failures: an assertion three files
over suddenly sees a ``MagicMock`` instead of the real object.

Mechanism: :func:`unittest.mock.patch.stopall` works by draining the class-level
list ``unittest.mock._patch._active_patches`` -- every started patcher appends
itself there and removes itself on ``stop()``. This auditor snapshots that list
(by object identity) before and after each test and reports patchers that appear
during the test and are still active at teardown.

``mock`` is treated as **strictly optional**, mirroring the ``random`` auditor's
numpy handling: this module never imports ``unittest.mock`` itself (so it adds
no import cost to suites that do not use it). It only inspects mock when the test
run has already imported it. If mock was never imported there can be no active
patches, so there is nothing to audit.
"""

from __future__ import annotations

import sys
from typing import Dict, List, Optional

from .base import LEAK, Auditor, Leak

#: Modules that may expose a ``_patch`` class with ``_active_patches``: the
#: stdlib module and the third-party ``mock`` backport.
_CANDIDATE_MODULES = ("unittest.mock", "mock")

_MISSING = object()


def _describe_patch(patch: object) -> str:
    """Return a short, human-readable subject for a started patcher.

    Best-effort and defensive: mock's patcher classes are private, so every
    attribute access is guarded and falls back to the class name.
    """
    # Attribute patchers (``patch`` / ``patch.object``) expose ``attribute`` and
    # a ``getter`` callable that resolves the object being patched.
    attribute = getattr(patch, "attribute", None)
    getter = getattr(patch, "getter", None)
    if attribute is not None and callable(getter):
        try:
            target = getter()
            target_name = getattr(target, "__name__", None) or type(target).__name__
            return f"{target_name}.{attribute}"
        except Exception:  # pragma: no cover - defensive
            return str(attribute)

    # ``patch.dict`` patchers expose ``in_dict`` (a dict or a dotted string).
    in_dict = getattr(patch, "in_dict", _MISSING)
    if in_dict is not _MISSING:
        name = getattr(in_dict, "__name__", None)
        if name is None:
            name = repr(in_dict)
            if len(name) > 60:
                name = name[:57] + "..."
        return f"dict({name})"

    return type(patch).__name__  # pragma: no cover - unexpected patcher type


class MockPatchAuditor(Auditor):
    """Audit ``unittest.mock`` for patches started but never stopped."""

    name = "mock"

    def capture(self) -> Optional[Dict[int, str]]:
        snapshot: Optional[Dict[int, str]] = None
        for modname in _CANDIDATE_MODULES:
            module = sys.modules.get(modname)
            if module is None:
                continue
            patch_cls = getattr(module, "_patch", None)
            active = getattr(patch_cls, "_active_patches", None)
            if not isinstance(active, list):
                continue
            if snapshot is None:
                snapshot = {}
            for patcher in list(active):
                snapshot[id(patcher)] = _describe_patch(patcher)
        return snapshot

    def diff(
        self,
        before: Optional[Dict[int, str]],
        after: Optional[Dict[int, str]],
    ) -> List[Leak]:
        # ``None`` means mock was not imported at that point, i.e. no patches
        # could have been active -- treat it as an empty snapshot.
        before_ids = set(before or {})
        after_map = after or {}
        started = [
            (pid, desc) for pid, desc in after_map.items() if pid not in before_ids
        ]
        leaks: List[Leak] = []
        for _pid, desc in sorted(started, key=lambda item: item[1]):
            leaks.append(
                Leak(
                    "mock",
                    f"unittest.mock patch not stopped: {desc}",
                    LEAK,
                    detail=desc,
                )
            )
        return leaks
