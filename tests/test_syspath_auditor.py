"""Unit tests for :class:`SysPathAuditor`."""

import sys

from pytest_hygiene.auditors.syspath import SysPathAuditor


def test_detects_added(monkeypatch):
    auditor = SysPathAuditor()
    before = auditor.capture()
    monkeypatch.syspath_prepend("/hygiene/ut/fake/path")  # auto-undone
    after = auditor.capture()

    leaks = auditor.diff(before, after)
    leak = next(leak for leak in leaks if leak.detail == "/hygiene/ut/fake/path")
    assert leak.aspect == "syspath"
    assert leak.severity == "leak"
    assert "added sys.path entry" in leak.message


def test_detects_removed():
    auditor = SysPathAuditor()
    marker = "/hygiene/ut/removable/path"
    sys.path.append(marker)
    before = auditor.capture()
    sys.path.remove(marker)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any(
            leak.detail == marker and "removed sys.path entry" in leak.message
            for leak in leaks
        )
    finally:
        while marker in sys.path:
            sys.path.remove(marker)


def test_no_change_no_leak():
    auditor = SysPathAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []
