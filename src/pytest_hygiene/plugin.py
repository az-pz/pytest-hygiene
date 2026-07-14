"""The pytest-hygiene plugin: option wiring, orchestration, and reporting.

The plugin snapshots global state around the *entire* runtest protocol
(setup + call + teardown) for every test and diffs the two snapshots. Capturing
around the whole lifecycle -- rather than just the call phase -- means state
that a fixture sets up and then correctly tears down nets to zero and is *not*
reported; only genuine leftovers are flagged.

Mechanism:
    * ``pytest_runtest_protocol`` (hookwrapper): take the *before* snapshot just
      before setup begins and stash it on the item.
    * ``pytest_runtest_makereport`` (hookwrapper, teardown phase): take the
      *after* snapshot once teardown has fully finished, diff, record leaks, and
      -- under ``--hygiene-strict`` -- fail the test via its teardown report.
    * ``pytest_terminal_summary``: print the grouped ``test hygiene`` section.

Under ``pytest-xdist`` each worker collects its own leaks and ships them to the
controller (``pytest_sessionfinish`` -> ``config.workeroutput``); the controller
merges them (``pytest_testnodedown``) before rendering the summary.
"""

from __future__ import annotations

import fnmatch
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Sequence

import pytest

from . import report
from .auditors import ALL_AUDITORS, build_auditors, get_auditor_names
from .auditors.base import LEAK, Auditor, Leak

PLUGIN_NAME = "pytest_hygiene_runtime"
_BEFORE_ATTR = "_pytest_hygiene_before_snapshot"


class _CaptureError:
    """Sentinel recorded when an auditor's ``capture()`` raises."""

    __slots__ = ("aspect", "error")

    def __init__(self, aspect: str, error: BaseException) -> None:
        self.aspect = aspect
        self.error = error


# --------------------------------------------------------------------------- #
# Option / ini registration
# --------------------------------------------------------------------------- #
def pytest_addoption(parser: pytest.Parser) -> None:
    group = parser.getgroup("hygiene", "pytest-hygiene: audit test isolation / state leaks")
    group.addoption(
        "--hygiene",
        action="store_true",
        default=None,
        dest="hygiene",
        help="Enable pytest-hygiene auditing (default: on).",
    )
    group.addoption(
        "--no-hygiene",
        action="store_false",
        dest="hygiene",
        help="Disable pytest-hygiene auditing.",
    )
    group.addoption(
        "--hygiene-strict",
        action="store_true",
        default=None,
        dest="hygiene_strict",
        help="Fail (via the teardown phase) any test that leaks state.",
    )
    group.addoption(
        "--hygiene-aspects",
        action="store",
        default=None,
        dest="hygiene_aspects",
        metavar="A,B,...",
        help="Comma-separated auditor names to enable (default: all). "
        "Available: " + ",".join(get_auditor_names()) + ".",
    )
    group.addoption(
        "--hygiene-verbose",
        action="store_true",
        default=None,
        dest="hygiene_verbose",
        help="Also report info/warning items (new modules, RNG use, daemon threads).",
    )

    parser.addini("hygiene", "Enable pytest-hygiene auditing.", type="bool", default=True)
    parser.addini(
        "hygiene_strict",
        "Fail tests that leak global state.",
        type="bool",
        default=False,
    )
    parser.addini(
        "hygiene_verbose",
        "Report info/warning severity items too.",
        type="bool",
        default=False,
    )
    parser.addini(
        "hygiene_aspects",
        "Comma/space-separated auditor names to enable (default: all).",
        type="args",
        default=[],
    )
    parser.addini(
        "hygiene_allow",
        "Allow patterns (glob or exact) suppressing benign leaks; one per line. "
        "Format: 'SUBJECT' (env var / module / path / thread name) or "
        "'aspect:SUBJECT' to scope to one auditor.",
        type="linelist",
        default=[],
    )


def _parse_aspects(raw: Any) -> Optional[List[str]]:
    """Normalise a CLI string or ini list of aspect names to a clean list.

    Returns ``None`` to mean "all auditors".
    """
    if raw is None:
        return None
    if isinstance(raw, str):
        tokens = raw.replace(",", " ").split()
    else:
        tokens = []
        for item in raw:
            tokens.extend(str(item).replace(",", " ").split())
    names = [token for token in tokens if token]
    return names or None


def _resolve(config: pytest.Config, option: str, ini: str) -> Any:
    """CLI option (if set) wins over the ini value."""
    value = config.getoption(option)
    if value is None:
        return config.getini(ini)
    return value


def pytest_configure(config: pytest.Config) -> None:
    enabled = _resolve(config, "hygiene", "hygiene")
    if not enabled:
        return

    strict = bool(_resolve(config, "hygiene_strict", "hygiene_strict"))
    verbose = bool(_resolve(config, "hygiene_verbose", "hygiene_verbose"))

    aspects_opt = config.getoption("hygiene_aspects")
    raw_aspects = aspects_opt if aspects_opt is not None else config.getini("hygiene_aspects")
    names = _parse_aspects(raw_aspects)
    allow = list(config.getini("hygiene_allow") or [])

    plugin = HygienePlugin(names=names, strict=strict, verbose=verbose, allow=allow)
    config.pluginmanager.register(plugin, PLUGIN_NAME)

    if plugin.unknown_names:
        config.issue_config_time_warning(
            pytest.PytestConfigWarning(
                "pytest-hygiene: unknown aspect(s) ignored: "
                + ", ".join(plugin.unknown_names)
            ),
            stacklevel=2,
        )


# --------------------------------------------------------------------------- #
# Runtime plugin
# --------------------------------------------------------------------------- #
class HygienePlugin:
    """Holds active auditors and per-test leak records for one session."""

    def __init__(
        self,
        names: Optional[List[str]],
        strict: bool,
        verbose: bool,
        allow: Sequence[str],
    ) -> None:
        self.strict = strict
        self.verbose = verbose
        self.allow = list(allow)

        selected = names if names is not None else get_auditor_names()
        self.unknown_names: List[str] = [n for n in selected if n not in ALL_AUDITORS]
        self.active_names: List[str] = [n for n in selected if n in ALL_AUDITORS]
        self.auditors: List[Auditor] = build_auditors(self.active_names)
        self._leaks_by_test: "OrderedDict[str, List[Leak]]" = OrderedDict()

    # -- snapshotting / diffing -------------------------------------------- #
    def _capture(self) -> Dict[str, Any]:
        snapshot: Dict[str, Any] = {}
        for auditor in self.auditors:
            try:
                snapshot[auditor.name] = auditor.capture()
            except Exception as exc:  # pragma: no cover - defensive
                snapshot[auditor.name] = _CaptureError(auditor.name, exc)
        return snapshot

    def _compute_leaks(self, before: Dict[str, Any], after: Dict[str, Any]) -> List[Leak]:
        collected: List[Leak] = []
        for auditor in self.auditors:
            b = before.get(auditor.name)
            a = after.get(auditor.name)
            if isinstance(b, _CaptureError) or isinstance(a, _CaptureError):
                continue
            try:
                found = auditor.diff(b, a)
            except Exception:  # pragma: no cover - defensive
                continue
            for leak in found:
                if not self._is_allowed(leak):
                    collected.append(leak)
        return collected

    def _is_allowed(self, leak: Leak) -> bool:
        if not self.allow:
            return False
        subject = leak.detail if isinstance(leak.detail, str) else None
        if subject is None:
            return False
        for pattern in self.allow:
            scope, sep, sub = pattern.partition(":")
            if sep and scope in ALL_AUDITORS:
                if scope == leak.aspect and fnmatch.fnmatchcase(subject, sub):
                    return True
            elif fnmatch.fnmatchcase(subject, pattern):
                return True
        return False

    # -- hooks ------------------------------------------------------------- #
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_protocol(self, item: pytest.Item, nextitem):
        # Snapshot before setup begins so fixture setup+teardown nets to zero.
        setattr(item, _BEFORE_ATTR, self._capture())
        yield

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item: pytest.Item, call):
        outcome = yield
        if call.when != "teardown":
            return
        before = getattr(item, _BEFORE_ATTR, None)
        if before is None:
            return
        try:
            delattr(item, _BEFORE_ATTR)
        except AttributeError:  # pragma: no cover - defensive
            pass

        after = self._capture()
        leaks = self._compute_leaks(before, after)
        if leaks:
            self._leaks_by_test[item.nodeid] = leaks

        if self.strict:
            real = [leak for leak in leaks if leak.severity == LEAK]
            if real:
                report_obj = outcome.get_result()
                if report_obj.outcome != "failed":
                    report_obj.outcome = "failed"
                    report_obj.longrepr = _strict_longrepr(item.nodeid, real)

    @pytest.hookimpl(trylast=True)
    def pytest_terminal_summary(self, terminalreporter, exitstatus, config) -> None:
        report.render_terminal_summary(
            terminalreporter,
            self._leaks_by_test,
            verbose=self.verbose,
            active_names=self.active_names,
            unknown_names=self.unknown_names,
        )

    # -- pytest-xdist aggregation ------------------------------------------ #
    # Under xdist, tests run in worker subprocesses; each worker collects its
    # own leaks but only the controller prints the terminal summary. We ship
    # each worker's leaks back to the controller so the ``test hygiene`` section
    # reflects the whole distributed run. (Strict-mode teardown failures already
    # propagate through xdist's normal report channel, so they need no special
    # handling here.)
    def pytest_sessionfinish(self, session) -> None:
        # Runs in every process. On an xdist worker, ``config.workeroutput`` is a
        # dict xdist ships back to the controller once this hook returns; on the
        # controller and in a non-xdist run it is absent, so this is a no-op.
        workeroutput = getattr(session.config, "workeroutput", None)
        if workeroutput is None:
            return
        workeroutput["hygiene_leaks"] = _serialize_leaks(self._leaks_by_test)

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node, error) -> None:
        # Runs only on the xdist controller, once per worker as it shuts down.
        workeroutput = getattr(node, "workeroutput", None) or {}
        data = workeroutput.get("hygiene_leaks")
        if not data:
            return
        for nodeid, leaks in _deserialize_leaks(data):
            self._leaks_by_test.setdefault(nodeid, []).extend(leaks)


def _serialize_leaks(
    leaks_by_test: "OrderedDict[str, List[Leak]]",
) -> Dict[str, List[Dict[str, str]]]:
    """Flatten collected leaks to plain data execnet can ship across processes.

    Only ``aspect``/``message``/``severity`` survive the trip: those are all the
    terminal summary needs, and a leak's ``detail`` may hold unpicklable objects
    (module references, signal handlers). Allowlisting and strict-mode failing
    already happened in the worker, so nothing downstream needs ``detail``.
    """
    return {
        nodeid: [
            {"aspect": leak.aspect, "message": leak.message, "severity": leak.severity}
            for leak in leaks
        ]
        for nodeid, leaks in leaks_by_test.items()
    }


def _deserialize_leaks(data: Dict[str, List[Dict[str, str]]]):
    """Rebuild :class:`Leak` objects from :func:`_serialize_leaks` output."""
    for nodeid, leak_dicts in data.items():
        yield nodeid, [
            Leak(d["aspect"], d["message"], d["severity"]) for d in leak_dicts
        ]


def _strict_longrepr(nodeid: str, leaks: Sequence[Leak]) -> str:
    lines = ["pytest-hygiene: test leaked global state (--hygiene-strict)", ""]
    for leak in leaks:
        lines.append(f"  [{leak.aspect}] {leak.message}")
    return "\n".join(lines)
