"""Unit tests for :class:`EnvVarsAuditor`.

Each test restores any environment change (via ``monkeypatch``) so the suite
does not pollute itself -- pytest-hygiene should keep its own house clean.
"""

import os

from pytest_hygiene.auditors.env import EnvVarsAuditor


def test_capture_returns_a_copy():
    auditor = EnvVarsAuditor()
    snap = auditor.capture()
    assert isinstance(snap, dict)
    snap["HYGIENE_UT_NOT_REAL"] = "x"
    assert "HYGIENE_UT_NOT_REAL" not in os.environ


def test_detects_added(monkeypatch):
    auditor = EnvVarsAuditor()
    before = auditor.capture()
    monkeypatch.setenv("HYGIENE_UT_ADDED", "1")
    after = auditor.capture()

    leaks = auditor.diff(before, after)
    leak = next(leak for leak in leaks if leak.detail == "HYGIENE_UT_ADDED")
    assert leak.aspect == "env"
    assert leak.severity == "leak"
    assert "set env var" in leak.message


def test_detects_removed(monkeypatch):
    monkeypatch.setenv("HYGIENE_UT_REMOVED", "1")
    auditor = EnvVarsAuditor()
    before = auditor.capture()
    monkeypatch.delenv("HYGIENE_UT_REMOVED")
    after = auditor.capture()

    leaks = auditor.diff(before, after)
    assert any(
        leak.detail == "HYGIENE_UT_REMOVED" and "deleted" in leak.message
        for leak in leaks
    )


def test_detects_changed(monkeypatch):
    monkeypatch.setenv("HYGIENE_UT_CHANGED", "old")
    auditor = EnvVarsAuditor()
    before = auditor.capture()
    monkeypatch.setenv("HYGIENE_UT_CHANGED", "new")
    after = auditor.capture()

    leaks = auditor.diff(before, after)
    leak = next(leak for leak in leaks if leak.detail == "HYGIENE_UT_CHANGED")
    assert "changed" in leak.message
    assert "old" in leak.message and "new" in leak.message


def test_no_change_no_leak():
    auditor = EnvVarsAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []


def test_pytest_current_test_is_excluded():
    # pytest sets PYTEST_CURRENT_TEST while a test runs; it is pytest's own
    # bookkeeping, so capture() must never surface it as a leak.
    assert "PYTEST_CURRENT_TEST" in os.environ
    auditor = EnvVarsAuditor()
    assert "PYTEST_CURRENT_TEST" not in auditor.capture()
