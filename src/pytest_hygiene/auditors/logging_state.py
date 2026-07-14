"""Logging-state auditor.

Detects a test that reconfigures the root logger and does not restore it:
adding or removing handlers (a frequent ``logging.basicConfig`` /
``addHandler`` leak), changing the root level, or leaving ``logging.disable``
set. Any of these silently changes how later tests emit or capture logs.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from .base import LEAK, Auditor, Leak


class LoggingAuditor(Auditor):
    """Audit the root logger's level, handlers, and global disable level."""

    name = "logging"

    def capture(self) -> Dict[str, Any]:
        root = logging.getLogger()
        return {
            "level": root.level,
            # Keep the handler objects alive so identity comparison is stable.
            "handlers": list(root.handlers),
            "disable": logging.root.manager.disable,
        }

    def diff(self, before: Dict[str, Any], after: Dict[str, Any]) -> List[Leak]:
        leaks: List[Leak] = []

        if before["level"] != after["level"]:
            leaks.append(
                Leak(
                    "logging",
                    "root logger level changed: "
                    f"{logging.getLevelName(before['level'])} -> "
                    f"{logging.getLevelName(after['level'])}",
                    LEAK,
                )
            )

        before_handlers = before["handlers"]
        after_handlers = after["handlers"]
        before_ids = {id(h) for h in before_handlers}
        after_ids = {id(h) for h in after_handlers}
        for handler in after_handlers:
            if id(handler) not in before_ids:
                leaks.append(
                    Leak(
                        "logging",
                        f"added handler to root logger: {handler!r}",
                        LEAK,
                        detail=type(handler).__name__,
                    )
                )
        for handler in before_handlers:
            if id(handler) not in after_ids:
                leaks.append(
                    Leak(
                        "logging",
                        f"removed handler from root logger: {handler!r}",
                        LEAK,
                        detail=type(handler).__name__,
                    )
                )

        if before["disable"] != after["disable"]:
            leaks.append(
                Leak(
                    "logging",
                    "logging.disable level changed: "
                    f"{logging.getLevelName(before['disable'])} -> "
                    f"{logging.getLevelName(after['disable'])}",
                    LEAK,
                )
            )

        return leaks
