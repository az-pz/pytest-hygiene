"""Rendering of the end-of-session ``test hygiene`` terminal summary."""

from __future__ import annotations

from typing import Dict, List, Mapping, Sequence

from .auditors.base import INFO, LEAK, WARNING, Leak

# Per-severity terminal markup (kwargs accepted by pytest's TerminalWriter).
_SEVERITY_MARKUP = {
    LEAK: {"red": True, "bold": True},
    WARNING: {"yellow": True},
    INFO: {"cyan": True},
}
_SEVERITY_LABEL = {LEAK: "LEAK", WARNING: "warn", INFO: "info"}

# Severities shown when --hygiene-verbose is *not* set.
_DEFAULT_SEVERITIES = frozenset({LEAK})


def visible_leaks(leaks: Sequence[Leak], *, verbose: bool) -> List[Leak]:
    """Filter ``leaks`` down to the severities visible for the current mode."""
    if verbose:
        return list(leaks)
    return [leak for leak in leaks if leak.severity in _DEFAULT_SEVERITIES]


def render_terminal_summary(
    terminalreporter,
    leaks_by_test: Mapping[str, Sequence[Leak]],
    *,
    verbose: bool,
    active_names: Sequence[str],
    unknown_names: Sequence[str] = (),
) -> None:
    """Write the ``test hygiene`` section to pytest's terminal reporter.

    Args:
        terminalreporter: pytest's ``TerminalReporter``.
        leaks_by_test: Ordered mapping of test nodeid -> collected leaks.
        verbose: Whether ``warning``/``info`` severities should be shown.
        active_names: Names of the auditors that ran (for the header line).
        unknown_names: Any unrecognised ``--hygiene-aspects`` names to warn about.
    """
    tw = terminalreporter

    if unknown_names:
        tw.write_sep("-", "test hygiene", yellow=True)
        tw.write_line(
            "unknown hygiene aspect(s) ignored: " + ", ".join(sorted(unknown_names)),
            yellow=True,
        )

    # Filter each test's leaks by visibility, dropping now-empty tests.
    visible: Dict[str, List[Leak]] = {}
    for nodeid, leaks in leaks_by_test.items():
        shown = visible_leaks(leaks, verbose=verbose)
        if shown:
            visible[nodeid] = shown

    if not visible:
        if verbose:
            tw.write_sep("-", "test hygiene", green=True)
            tw.write_line(
                "no state leaks detected across "
                f"{len(active_names)} auditor(s): all tests left global state clean.",
                green=True,
            )
        return

    total = sum(len(v) for v in visible.values())
    tw.write_sep("=", "test hygiene", red=True, bold=True)
    tw.write_line(
        f"{total} state leak(s) detected across {len(visible)} test(s) "
        f"(auditors: {', '.join(active_names)}):"
    )

    for nodeid, leaks in visible.items():
        tw.write_line("")
        tw.write_line(nodeid, bold=True)
        for leak in leaks:
            markup = _SEVERITY_MARKUP.get(leak.severity, {})
            label = _SEVERITY_LABEL.get(leak.severity, leak.severity)
            tw.write("  ")
            tw.write(f"{label} ", **markup)
            tw.write(f"[{leak.aspect}] ", bold=True)
            tw.write_line(leak.message)
