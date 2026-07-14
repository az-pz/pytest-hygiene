"""Unit tests for the terminal report rendering helpers."""

from pytest_hygiene.auditors.base import INFO, LEAK, WARNING, Leak
from pytest_hygiene.report import render_terminal_summary, visible_leaks


class FakeTW:
    """Minimal stand-in for pytest's TerminalReporter/TerminalWriter."""

    def __init__(self):
        self.lines = []
        self.seps = []

    def write_sep(self, sep, title, **markup):
        self.seps.append(title)
        self.lines.append(f"=SEP= {title}")

    def write_line(self, text, **markup):
        self.lines.append(text)

    def write(self, text, **markup):
        if self.lines:
            self.lines[-1] += text
        else:
            self.lines.append(text)

    @property
    def text(self):
        return "\n".join(self.lines)


def _leaks():
    return [
        Leak("env", "set env var FOO", LEAK, detail="FOO"),
        Leak("random", "consumed global random", WARNING, detail=None),
        Leak("sysmodules", "imported new module x", INFO, detail="x"),
    ]


def test_visible_leaks_default_shows_only_leak():
    shown = visible_leaks(_leaks(), verbose=False)
    assert [leak.severity for leak in shown] == [LEAK]


def test_visible_leaks_verbose_shows_all():
    shown = visible_leaks(_leaks(), verbose=True)
    assert len(shown) == 3


def test_render_default_lists_leaking_test_and_aspect():
    tw = FakeTW()
    render_terminal_summary(
        tw,
        {"tests/test_x.py::test_foo": _leaks()},
        verbose=False,
        active_names=["env", "random"],
    )
    assert "test hygiene" in tw.seps
    assert "tests/test_x.py::test_foo" in tw.text
    assert "set env var FOO" in tw.text
    # Non-verbose: warning/info items are hidden.
    assert "consumed global random" not in tw.text
    assert "imported new module x" not in tw.text


def test_render_verbose_includes_warning_and_info():
    tw = FakeTW()
    render_terminal_summary(
        tw,
        {"tests/test_x.py::test_foo": _leaks()},
        verbose=True,
        active_names=["env", "random", "sysmodules"],
    )
    assert "consumed global random" in tw.text
    assert "imported new module x" in tw.text


def test_render_quiet_when_clean_and_not_verbose():
    tw = FakeTW()
    render_terminal_summary(tw, {}, verbose=False, active_names=["env"])
    assert tw.text == ""


def test_render_clean_bill_of_health_in_verbose():
    tw = FakeTW()
    render_terminal_summary(tw, {}, verbose=True, active_names=["env", "cwd"])
    assert "no state leaks detected" in tw.text


def test_render_reports_unknown_aspects():
    tw = FakeTW()
    render_terminal_summary(
        tw,
        {},
        verbose=False,
        active_names=["env"],
        unknown_names=["bogus"],
    )
    assert "unknown hygiene aspect(s) ignored: bogus" in tw.text


def test_render_info_only_test_hidden_by_default():
    # A test whose only leak is info-level must not appear in default output.
    tw = FakeTW()
    render_terminal_summary(
        tw,
        {"t::a": [Leak("sysmodules", "imported new module x", INFO, detail="x")]},
        verbose=False,
        active_names=["sysmodules"],
    )
    assert tw.text == ""
