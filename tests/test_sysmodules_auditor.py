"""Unit tests for :class:`SysModulesAuditor`.

Replacement/deletion detection is exercised with synthetic snapshots so the
real ``sys.modules`` is never mutated.
"""

import sys
import types

from pytest_hygiene.auditors.sysmodules import SysModulesAuditor


def _fake(name="hyg_fake_module"):
    return types.ModuleType(name)


def test_detects_replacement():
    auditor = SysModulesAuditor()
    before = {"hyg_fake": _fake()}
    after = {"hyg_fake": _fake()}  # same name, different object

    leaks = auditor.diff(before, after)
    assert len(leaks) == 1
    assert leaks[0].severity == "leak"
    assert leaks[0].detail == "hyg_fake"
    assert "replaced" in leaks[0].message


def test_detects_deletion():
    auditor = SysModulesAuditor()
    leaks = auditor.diff({"hyg_fake": _fake()}, {})
    assert len(leaks) == 1
    assert leaks[0].severity == "leak"
    assert "removed" in leaks[0].message


def test_added_module_is_info_only():
    auditor = SysModulesAuditor()
    leaks = auditor.diff({}, {"hyg_fake": _fake()})
    assert len(leaks) == 1
    assert leaks[0].severity == "info"
    assert "imported new module" in leaks[0].message


def test_same_object_not_flagged():
    auditor = SysModulesAuditor()
    module = _fake()
    assert auditor.diff({"hyg_fake": module}, {"hyg_fake": module}) == []


def test_capture_is_a_snapshot_of_sys_modules():
    auditor = SysModulesAuditor()
    snap = auditor.capture()
    assert snap["sys"] is sys
    # Capturing twice with nothing imported in between yields no leaks.
    assert auditor.diff(auditor.capture(), auditor.capture()) == []
