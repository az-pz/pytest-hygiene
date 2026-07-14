"""Unit tests for :class:`SignalHandlersAuditor`.

The one test that mutates a real handler restores it in a ``finally`` so the
change never leaks past the test.
"""

import signal

from pytest_hygiene.auditors.signal_handlers import (
    SignalHandlersAuditor,
    _handler_name,
)

SIGINT = int(signal.SIGINT)
SIGTERM = int(signal.SIGTERM)


def _handler(signum, frame):  # pragma: no cover - never actually invoked
    pass


def test_diff_flags_changed_handler():
    auditor = SignalHandlersAuditor()
    before = {SIGINT: signal.SIG_DFL}
    after = {SIGINT: _handler}
    leaks = auditor.diff(before, after)
    assert len(leaks) == 1
    assert leaks[0].aspect == "signal"
    assert leaks[0].severity == "leak"
    assert leaks[0].detail == "SIGINT"
    assert "SIG_DFL" in leaks[0].message
    assert "SIGINT" in leaks[0].message


def test_diff_ignores_unchanged_handlers():
    auditor = SignalHandlersAuditor()
    before = {SIGINT: signal.SIG_DFL, SIGTERM: signal.SIG_IGN}
    assert auditor.diff(before, dict(before)) == []


def test_diff_only_compares_common_signals():
    # A signal present in just one snapshot (platform / thread differences) is
    # not a leak.
    auditor = SignalHandlersAuditor()
    before = {SIGINT: signal.SIG_DFL}
    after = {999: signal.SIG_IGN}
    assert auditor.diff(before, after) == []


def test_capture_snapshots_valid_signals():
    auditor = SignalHandlersAuditor()
    snapshot = auditor.capture()
    assert isinstance(snapshot, dict)
    assert SIGINT in snapshot


def test_no_change_no_leak():
    auditor = SignalHandlersAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []


def test_real_handler_change_is_detected():
    auditor = SignalHandlersAuditor()
    original = signal.getsignal(signal.SIGINT)
    before = auditor.capture()
    signal.signal(signal.SIGINT, _handler)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any(leak.detail == "SIGINT" for leak in leaks)
    finally:
        signal.signal(signal.SIGINT, original)


def test_handler_name_renders_special_values():
    assert _handler_name(signal.SIG_DFL) == "SIG_DFL"
    assert _handler_name(signal.SIG_IGN) == "SIG_IGN"
    assert _handler_name(None) == "<not from Python>"
    assert _handler_name(_handler) == "_handler"
