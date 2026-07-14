"""Unit tests for :class:`RandomStateAuditor` (stdlib ``random`` path)."""

import random

from pytest_hygiene.auditors.random_state import RandomStateAuditor


def test_detects_global_rng_consumption():
    auditor = RandomStateAuditor()
    state = random.getstate()
    try:
        before = auditor.capture()
        random.random()  # advances the global RNG
        after = auditor.capture()

        leaks = auditor.diff(before, after)
        leak = next(leak for leak in leaks if leak.aspect == "random")
        assert leak.severity == "warning"
        assert "global random" in leak.message.lower()
    finally:
        random.setstate(state)


def test_no_change_no_leak():
    auditor = RandomStateAuditor()
    state = random.getstate()
    try:
        before = auditor.capture()
        after = auditor.capture()
        assert auditor.diff(before, after) == []
    finally:
        random.setstate(state)


def test_reseed_is_detected():
    auditor = RandomStateAuditor()
    state = random.getstate()
    try:
        before = auditor.capture()
        random.seed(12345)
        after = auditor.capture()
        assert any(leak.aspect == "random" for leak in auditor.diff(before, after))
    finally:
        random.setstate(state)
