"""Unit tests for the auditor registry."""

import pytest

from pytest_hygiene.auditors import (
    ALL_AUDITORS,
    Auditor,
    build_auditors,
    get_auditor_names,
)


EXPECTED_NAMES = [
    "env",
    "cwd",
    "syspath",
    "sysmodules",
    "warnings",
    "logging",
    "threads",
    "random",
    "mock",
    "signal",
]


def test_all_expected_auditors_registered():
    assert get_auditor_names() == EXPECTED_NAMES


def test_registry_values_are_auditor_subclasses():
    for cls in ALL_AUDITORS.values():
        assert issubclass(cls, Auditor)


def test_registry_key_matches_class_name_attr():
    for name, cls in ALL_AUDITORS.items():
        assert cls.name == name


def test_build_all_by_default():
    built = build_auditors()
    assert [a.name for a in built] == EXPECTED_NAMES
    assert all(isinstance(a, Auditor) for a in built)


def test_build_selected_preserves_requested_order():
    built = build_auditors(["threads", "env"])
    assert [a.name for a in built] == ["threads", "env"]


def test_build_skips_unknown_names():
    built = build_auditors(["env", "does-not-exist"])
    assert [a.name for a in built] == ["env"]


def test_every_auditor_roundtrips_clean():
    # diff(capture(), capture()) with no state change must be empty for all.
    for auditor in build_auditors():
        assert auditor.diff(auditor.capture(), auditor.capture()) == []
