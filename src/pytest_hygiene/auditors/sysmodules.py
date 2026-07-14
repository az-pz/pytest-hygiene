"""``sys.modules`` auditor.

Detects modules that a test *replaces* (same name, different object -- e.g. a
leftover ``importlib.reload`` or an unpatched ``sys.modules['x'] = fake``) or
*deletes*. Both break later tests that import the affected name. Newly *added*
modules are almost always benign first-time imports, so they are reported as
``info`` and shown only in verbose mode to avoid drowning real leaks in noise.

Module *identity* is tracked by holding the module object itself (compared with
``is``) rather than ``id()``, which could be reused after garbage collection and
mask a replacement.
"""

from __future__ import annotations

import sys
from types import ModuleType
from typing import Dict, List, Optional

from .base import INFO, LEAK, Auditor, Leak


class SysModulesAuditor(Auditor):
    """Audit ``sys.modules`` for replaced, deleted, or newly imported modules."""

    name = "sysmodules"

    def capture(self) -> Dict[str, Optional[ModuleType]]:
        # Shallow copy: keeps the same module object references so identity can
        # be compared reliably in diff().
        return dict(sys.modules)

    def diff(
        self,
        before: Dict[str, Optional[ModuleType]],
        after: Dict[str, Optional[ModuleType]],
    ) -> List[Leak]:
        leaks: List[Leak] = []
        before_keys = set(before)
        after_keys = set(after)
        for name in sorted(before_keys & after_keys):
            if before[name] is not after[name]:
                leaks.append(
                    Leak(
                        "sysmodules",
                        f"replaced module {name!r} in sys.modules",
                        LEAK,
                        detail=name,
                    )
                )
        for name in sorted(before_keys - after_keys):
            leaks.append(
                Leak(
                    "sysmodules",
                    f"removed module {name!r} from sys.modules",
                    LEAK,
                    detail=name,
                )
            )
        for name in sorted(after_keys - before_keys):
            leaks.append(
                Leak(
                    "sysmodules",
                    f"imported new module {name!r}",
                    INFO,
                    detail=name,
                )
            )
        return leaks
