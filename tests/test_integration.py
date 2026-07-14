"""End-to-end integration tests driving real sub-pytest runs via ``pytester``.

Polluting scenarios use ``runpytest_subprocess`` so that state a sample test
leaks (env vars, cwd, threads) cannot contaminate this outer test process. The
plugin auto-loads in the subprocess through its ``pytest11`` entry point.
"""

import pytest


def test_env_leak_is_summarised(pytester):
    pytester.makepyfile(
        """
        import os

        def test_leaks_env():
            os.environ["HYG_LEAK_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*test_leaks_env*"])
    result.stdout.fnmatch_lines(["*HYG_LEAK_ENV*"])


def test_cwd_leak_is_summarised(pytester):
    pytester.makepyfile(
        """
        import os
        import tempfile

        def test_leaks_cwd():
            os.chdir(tempfile.gettempdir())
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*changed working directory*"])


def test_thread_leak_is_summarised(pytester):
    # The non-daemon thread stays alive at teardown (so it is flagged) but
    # self-releases after a short sleep so the subprocess can exit cleanly.
    pytester.makepyfile(
        """
        import threading
        import time

        def test_leaks_thread():
            threading.Thread(target=lambda: time.sleep(2.0), name="hyg-leaker").start()
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*non-daemon thread*"])
    result.stdout.fnmatch_lines(["*hyg-leaker*"])


def test_strict_turns_leak_into_error(pytester):
    pytester.makepyfile(
        """
        import os

        def test_leaks_env_strict():
            os.environ["HYG_STRICT_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("--hygiene-strict")
    # The call passes; the teardown-phase failure is categorised as an error.
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(["*--hygiene-strict*"])
    assert result.ret != 0


def test_no_hygiene_disables_everything(pytester):
    pytester.makepyfile(
        """
        import os

        def test_leaks_but_ignored():
            os.environ["HYG_DISABLED_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("--no-hygiene")
    result.assert_outcomes(passed=1)
    assert "test hygiene" not in result.stdout.str()
    assert "HYG_DISABLED_ENV" not in result.stdout.str()


def test_fixture_setup_teardown_not_flagged(pytester):
    # A fixture that sets state in setup and correctly removes it in teardown
    # must net to zero -- proving capture spans the *whole* lifecycle.
    pytester.makepyfile(
        """
        import os
        import pytest

        @pytest.fixture
        def env_var():
            os.environ["HYG_FIXTURE_ENV"] = "1"
            yield
            del os.environ["HYG_FIXTURE_ENV"]

        def test_uses_fixture(env_var):
            assert os.environ["HYG_FIXTURE_ENV"] == "1"
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    assert "HYG_FIXTURE_ENV" not in result.stdout.str()
    # No leaks at all -> no hygiene section by default.
    assert "test hygiene" not in result.stdout.str()


def test_allow_suppresses_known_leak(pytester):
    pytester.makepyfile(
        """
        import os

        def test_allowed_leak():
            os.environ["HYG_ALLOWED_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("-o", "hygiene_allow=HYG_ALLOWED_ENV")
    result.assert_outcomes(passed=1)
    assert "HYG_ALLOWED_ENV" not in result.stdout.str()
    assert "test hygiene" not in result.stdout.str()


def test_allow_glob_suppresses_known_leak(pytester):
    pytester.makepyfile(
        """
        import os

        def test_allowed_glob_leak():
            os.environ["HYG_GLOB_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("-o", "hygiene_allow=HYG_GLOB_*")
    result.assert_outcomes(passed=1)
    assert "HYG_GLOB_ENV" not in result.stdout.str()


def test_aspects_limits_active_auditors(pytester):
    # Only the cwd auditor is active, so a leaked env var must go unreported.
    pytester.makepyfile(
        """
        import os

        def test_env_leak_ignored_by_aspect():
            os.environ["HYG_ASPECT_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("--hygiene-aspects=cwd")
    result.assert_outcomes(passed=1)
    assert "HYG_ASPECT_ENV" not in result.stdout.str()
    assert "test hygiene" not in result.stdout.str()


def test_unknown_aspect_is_reported(pytester):
    pytester.makepyfile(
        """
        def test_trivial():
            assert True
        """
    )
    result = pytester.runpytest_subprocess("--hygiene-aspects=bogus")
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*unknown hygiene aspect(s) ignored: bogus*"])


def test_verbose_prints_clean_bill_of_health(pytester):
    pytester.makepyfile(
        """
        def test_clean():
            assert 1 + 1 == 2
        """
    )
    result = pytester.runpytest_subprocess("--hygiene-verbose")
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*no state leaks detected*"])


def test_default_run_is_quiet_when_clean(pytester):
    pytester.makepyfile(
        """
        def test_clean():
            assert True
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    # Quiet by default: no hygiene section for a clean suite.
    assert "test hygiene" not in result.stdout.str()


def test_mock_leak_is_summarised(pytester):
    # A patch started but never stopped stays active into teardown. The target
    # lives on the test module so nothing pytest relies on is actually mocked.
    pytester.makepyfile(
        """
        from unittest import mock

        def leaky_target():
            return 1

        def test_leaks_patch():
            mock.patch(__name__ + ".leaky_target", return_value=2).start()
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*patch not stopped*"])
    result.stdout.fnmatch_lines(["*leaky_target*"])


def test_signal_leak_is_summarised(pytester):
    pytester.makepyfile(
        """
        import signal

        def test_leaks_signal():
            signal.signal(signal.SIGINT, signal.SIG_IGN)
        """
    )
    result = pytester.runpytest_subprocess()
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*SIGINT*"])


def test_xdist_aggregates_worker_leaks(pytester):
    # Under xdist the leak happens in a worker subprocess; without aggregation
    # the controller's summary would be empty. Skipped if xdist is unavailable.
    pytest.importorskip("xdist")
    pytester.makepyfile(
        """
        import os

        def test_leaks_env_on_worker():
            os.environ["HYG_XDIST_ENV"] = "1"
        """
    )
    result = pytester.runpytest_subprocess("-n", "1")
    result.assert_outcomes(passed=1)
    result.stdout.fnmatch_lines(["*test hygiene*"])
    result.stdout.fnmatch_lines(["*HYG_XDIST_ENV*"])
