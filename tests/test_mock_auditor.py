"""Unit tests for :class:`MockPatchAuditor`.

Every started patch is stopped in a ``finally`` so it never leaks into the rest
of the suite (the plugin dogfoods itself and would flag it).
"""

from unittest import mock

from pytest_hygiene.auditors.mock_patches import MockPatchAuditor, _describe_patch


def _helper():  # patch target for the attribute-patch tests
    return 1


def test_detects_unstopped_patch():
    auditor = MockPatchAuditor()
    before = auditor.capture()
    patcher = mock.patch(f"{__name__}._helper", return_value=2)
    patcher.start()
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        leak = next(leak for leak in leaks if "_helper" in leak.message)
        assert leak.aspect == "mock"
        assert leak.severity == "leak"
        assert "patch not stopped" in leak.message
        assert leak.detail.endswith("._helper")
    finally:
        patcher.stop()


def test_stopped_patch_not_flagged():
    auditor = MockPatchAuditor()
    before = auditor.capture()
    patcher = mock.patch(f"{__name__}._helper", return_value=2)
    patcher.start()
    patcher.stop()
    after = auditor.capture()
    assert auditor.diff(before, after) == []


def test_detects_unstopped_patch_object():
    auditor = MockPatchAuditor()
    target = mock.Mock()
    before = auditor.capture()
    patcher = mock.patch.object(target, "method", return_value=1)
    patcher.start()
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any("method" in leak.message for leak in leaks)
    finally:
        patcher.stop()


def test_detects_unstopped_patch_dict():
    auditor = MockPatchAuditor()
    before = auditor.capture()
    patcher = mock.patch.dict("os.environ", {"HYG_MOCK_DICT": "1"})
    patcher.start()
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any("dict(" in leak.message for leak in leaks)
    finally:
        patcher.stop()


def test_before_none_treats_active_patch_as_leak():
    # ``None`` before means mock was unimported at setup, so every currently
    # active patch was necessarily started during the test.
    auditor = MockPatchAuditor()
    leaks = auditor.diff(None, {123: "os.getcwd"})
    assert len(leaks) == 1
    assert leaks[0].detail == "os.getcwd"
    assert leaks[0].severity == "leak"


def test_none_and_empty_snapshots_are_clean():
    auditor = MockPatchAuditor()
    assert auditor.diff(None, None) == []
    assert auditor.diff({}, {}) == []
    assert auditor.diff(None, {}) == []


def test_capture_returns_mapping_when_mock_imported():
    # This module imports unittest.mock, so capture must return a dict snapshot.
    auditor = MockPatchAuditor()
    assert isinstance(auditor.capture(), dict)


def test_no_change_no_leak():
    auditor = MockPatchAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []


def test_describe_patch_falls_back_to_classname():
    class Weird:
        pass

    assert _describe_patch(Weird()) == "Weird"
