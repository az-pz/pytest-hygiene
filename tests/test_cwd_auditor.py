"""Unit tests for :class:`CwdAuditor`."""

from pytest_hygiene.auditors.cwd import CwdAuditor


def test_detects_chdir(monkeypatch, tmp_path):
    auditor = CwdAuditor()
    before = auditor.capture()
    monkeypatch.chdir(tmp_path)  # restored automatically on teardown
    after = auditor.capture()

    leaks = auditor.diff(before, after)
    assert len(leaks) == 1
    leak = leaks[0]
    assert leak.aspect == "cwd"
    assert leak.severity == "leak"
    assert "changed working directory" in leak.message


def test_no_change_no_leak():
    auditor = CwdAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []


def test_diff_of_equal_snapshots_is_empty():
    auditor = CwdAuditor()
    assert auditor.diff("/tmp/x", "/tmp/x") == []
    assert auditor.diff(None, None) == []
