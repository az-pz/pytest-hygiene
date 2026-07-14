"""Unit tests for :class:`LoggingAuditor`."""

import logging

from pytest_hygiene.auditors.logging_state import LoggingAuditor


def test_detects_added_handler():
    auditor = LoggingAuditor()
    root = logging.getLogger()
    before = auditor.capture()
    handler = logging.NullHandler()
    root.addHandler(handler)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any(
            "added handler" in leak.message and leak.detail == "NullHandler"
            for leak in leaks
        )
    finally:
        root.removeHandler(handler)


def test_detects_removed_handler():
    auditor = LoggingAuditor()
    root = logging.getLogger()
    handler = logging.NullHandler()
    root.addHandler(handler)
    before = auditor.capture()
    root.removeHandler(handler)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any("removed handler" in leak.message for leak in leaks)
    finally:
        if handler in root.handlers:
            root.removeHandler(handler)


def test_detects_level_change():
    auditor = LoggingAuditor()
    root = logging.getLogger()
    original = root.level
    target = logging.DEBUG if original != logging.DEBUG else logging.WARNING
    before = auditor.capture()
    root.setLevel(target)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any("root logger level changed" in leak.message for leak in leaks)
    finally:
        root.setLevel(original)


def test_detects_disable_change():
    auditor = LoggingAuditor()
    original = logging.root.manager.disable
    before = auditor.capture()
    logging.disable(logging.CRITICAL)
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        assert any("logging.disable level changed" in leak.message for leak in leaks)
    finally:
        logging.disable(original)


def test_no_change_no_leak():
    auditor = LoggingAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []
