"""Unit tests for pure helpers in :mod:`pytest_hygiene.plugin`.

These exercise aspect parsing and the allowlist matcher without spinning up a
full pytest session.
"""

from pytest_hygiene.auditors.base import LEAK, Leak
from pytest_hygiene.plugin import HygienePlugin, _parse_aspects


# -- _parse_aspects --------------------------------------------------------- #
def test_parse_none_means_all():
    assert _parse_aspects(None) is None


def test_parse_empty_string_means_all():
    assert _parse_aspects("") is None
    assert _parse_aspects("   ") is None


def test_parse_comma_separated_string():
    assert _parse_aspects("env,cwd,threads") == ["env", "cwd", "threads"]


def test_parse_mixed_comma_and_whitespace():
    assert _parse_aspects("env, cwd threads") == ["env", "cwd", "threads"]


def test_parse_list_input():
    assert _parse_aspects(["env", "cwd"]) == ["env", "cwd"]


def test_parse_list_with_embedded_commas():
    assert _parse_aspects(["env,cwd", "threads"]) == ["env", "cwd", "threads"]


# -- HygienePlugin selection ------------------------------------------------ #
def _plugin(names=None, allow=()):
    return HygienePlugin(names=names, strict=False, verbose=False, allow=list(allow))


def test_unknown_names_partitioned():
    plugin = _plugin(names=["env", "bogus", "cwd"])
    assert plugin.active_names == ["env", "cwd"]
    assert plugin.unknown_names == ["bogus"]


def test_default_selects_all_auditors():
    plugin = _plugin()
    assert plugin.active_names == [a.name for a in plugin.auditors]
    assert plugin.unknown_names == []


# -- allowlist matching ----------------------------------------------------- #
def test_allow_exact_match_suppresses():
    plugin = _plugin(allow=["HTTP_PROXY"])
    leak = Leak("env", "set env var HTTP_PROXY", LEAK, detail="HTTP_PROXY")
    assert plugin._is_allowed(leak) is True


def test_allow_glob_match_suppresses():
    plugin = _plugin(allow=["HYG_*"])
    leak = Leak("env", "set env var HYG_X", LEAK, detail="HYG_X")
    assert plugin._is_allowed(leak) is True


def test_allow_non_match_not_suppressed():
    plugin = _plugin(allow=["OTHER"])
    leak = Leak("env", "set env var HTTP_PROXY", LEAK, detail="HTTP_PROXY")
    assert plugin._is_allowed(leak) is False


def test_allow_scoped_to_aspect():
    plugin = _plugin(allow=["env:HTTP_PROXY"])
    match = Leak("env", "set env var HTTP_PROXY", LEAK, detail="HTTP_PROXY")
    other_aspect = Leak("syspath", "added", LEAK, detail="HTTP_PROXY")
    assert plugin._is_allowed(match) is True
    assert plugin._is_allowed(other_aspect) is False


def test_scope_prefix_not_an_auditor_is_treated_literally():
    # A Windows path 'C:\\foo' must not be mis-parsed as scope 'C'.
    plugin = _plugin(allow=[r"C:\some\path"])
    leak = Leak("cwd", "changed working directory", LEAK, detail=r"C:\some\path")
    assert plugin._is_allowed(leak) is True


def test_allow_ignores_leaks_without_string_detail():
    plugin = _plugin(allow=["*"])
    leak = Leak("warnings", "warnings.filters changed", LEAK, detail={"added": []})
    assert plugin._is_allowed(leak) is False


def test_empty_allowlist_allows_nothing():
    plugin = _plugin(allow=[])
    leak = Leak("env", "set env var X", LEAK, detail="X")
    assert plugin._is_allowed(leak) is False
