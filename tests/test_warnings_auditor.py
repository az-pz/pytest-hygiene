"""Unit tests for :class:`WarningsFilterAuditor`."""

import re
import warnings

from pytest_hygiene.auditors.warnings_filters import WarningsFilterAuditor


def test_detects_filter_mutation():
    auditor = WarningsFilterAuditor()
    with warnings.catch_warnings():  # restores warnings.filters on exit
        before = auditor.capture()
        warnings.simplefilter("ignore")
        after = auditor.capture()

    leaks = auditor.diff(before, after)
    assert len(leaks) == 1
    assert leaks[0].aspect == "warnings"
    assert leaks[0].severity == "leak"
    assert "warnings.filters" in leaks[0].message


def test_no_change_no_leak():
    auditor = WarningsFilterAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []


def test_equivalent_recompiled_filters_not_flagged():
    # Distinct but logically identical filters (fresh compiled patterns) must
    # not be reported thanks to normalisation.
    auditor = WarningsFilterAuditor()
    first = [("ignore", re.compile("msg"), UserWarning, re.compile("mod"), 0)]
    second = [("ignore", re.compile("msg"), UserWarning, re.compile("mod"), 0)]
    assert auditor.diff(first, second) == []
