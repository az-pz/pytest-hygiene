"""Unit tests for the optional numpy path of :class:`RandomStateAuditor`.

numpy is imported at module scope (via ``importorskip``) so it is already in
``sys.modules`` when the auditor captures -- mirroring the real-world case where
a project imports numpy at import time, not inside a test body.
"""

import pytest

numpy = pytest.importorskip("numpy")

from pytest_hygiene.auditors.random_state import RandomStateAuditor  # noqa: E402


def test_detects_numpy_global_rng_consumption():
    auditor = RandomStateAuditor()
    state = numpy.random.get_state()
    try:
        before = auditor.capture()
        numpy.random.random()  # advances numpy's global RNG
        after = auditor.capture()

        leaks = auditor.diff(before, after)
        assert any(
            leak.aspect == "random" and "numpy" in leak.message.lower()
            for leak in leaks
        )
    finally:
        numpy.random.set_state(state)


def test_numpy_no_change_no_leak():
    auditor = RandomStateAuditor()
    state = numpy.random.get_state()
    try:
        before = auditor.capture()
        after = auditor.capture()
        # No RNG consumed in either the stdlib or numpy generators.
        assert auditor.diff(before, after) == []
    finally:
        numpy.random.set_state(state)
