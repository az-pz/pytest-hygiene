"""Signal-handler auditor.

Detects a test that installs or changes a process ``signal`` handler and does
not restore it. Signal handlers are process-global: a test that registers a
``SIGTERM`` handler (or flips one to ``SIG_IGN``) and forgets to reset it
silently changes how the *whole* interpreter reacts to that signal for every
later test, and can swallow the very signals a CI runner uses to terminate a
hung suite.

Each valid signal's current handler (``signal.getsignal``) is snapshotted before
and after the test; a handler that differs and was not restored is a ``leak``.

``signal.getsignal`` is only meaningful on the main thread, so capture is fully
guarded: if it cannot be queried (e.g. called from a worker thread, or the
signal is not settable on the platform) that signal is simply skipped.
"""

from __future__ import annotations

import signal
from typing import Callable, Dict, List, Optional, Union

from .base import LEAK, Auditor, Leak

_Handler = Optional[Union[Callable, int, signal.Handlers]]


def _valid_signals() -> "frozenset[int]":
    try:
        return frozenset(int(s) for s in signal.valid_signals())
    except (AttributeError, ValueError):  # pragma: no cover - platform fallback
        return frozenset(int(s) for s in signal.Signals)


def _signal_name(signum: int) -> str:
    try:
        return signal.Signals(signum).name
    except ValueError:  # pragma: no cover - real-time signals etc.
        return f"signal {signum}"


def _handler_name(handler: _Handler) -> str:
    if handler is signal.SIG_DFL:
        return "SIG_DFL"
    if handler is signal.SIG_IGN:
        return "SIG_IGN"
    if handler is None:
        return "<not from Python>"
    return getattr(handler, "__name__", None) or repr(handler)


class SignalHandlersAuditor(Auditor):
    """Audit ``signal.getsignal`` for handlers changed and not restored."""

    name = "signal"

    def capture(self) -> Dict[int, _Handler]:
        snapshot: Dict[int, _Handler] = {}
        for signum in _valid_signals():
            try:
                snapshot[signum] = signal.getsignal(signum)
            except (ValueError, OSError, RuntimeError):
                # Not the main thread, or the signal is not queryable here.
                continue
        return snapshot

    def diff(
        self, before: Dict[int, _Handler], after: Dict[int, _Handler]
    ) -> List[Leak]:
        leaks: List[Leak] = []
        for signum in sorted(set(before) & set(after)):
            if before[signum] != after[signum]:
                name = _signal_name(signum)
                leaks.append(
                    Leak(
                        "signal",
                        f"changed {name} handler: "
                        f"{_handler_name(before[signum])} -> "
                        f"{_handler_name(after[signum])}",
                        LEAK,
                        detail=name,
                    )
                )
        return leaks
