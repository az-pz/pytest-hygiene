"""Unit tests for :class:`ThreadsAuditor`.

Every spawned thread is released and joined before the test returns so it never
lingers into the rest of the suite.
"""

import threading

from pytest_hygiene.auditors.threads import ThreadsAuditor


def test_flags_non_daemon_thread_as_leak():
    auditor = ThreadsAuditor()
    before = auditor.capture()
    stop = threading.Event()
    thread = threading.Thread(target=stop.wait, name="hyg-nondaemon")
    thread.start()
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        leak = next(leak for leak in leaks if leak.detail == "hyg-nondaemon")
        assert leak.aspect == "threads"
        assert leak.severity == "leak"
        assert "non-daemon thread" in leak.message
    finally:
        stop.set()
        thread.join()


def test_flags_daemon_thread_as_warning():
    auditor = ThreadsAuditor()
    before = auditor.capture()
    stop = threading.Event()
    thread = threading.Thread(target=stop.wait, name="hyg-daemon", daemon=True)
    thread.start()
    try:
        after = auditor.capture()
        leaks = auditor.diff(before, after)
        leak = next(leak for leak in leaks if leak.detail == "hyg-daemon")
        assert leak.severity == "warning"
        assert "daemon thread" in leak.message
    finally:
        stop.set()
        thread.join()


def test_finished_thread_not_flagged():
    auditor = ThreadsAuditor()
    before = auditor.capture()
    thread = threading.Thread(target=lambda: None)
    thread.start()
    thread.join()  # finished before the "after" snapshot
    after = auditor.capture()
    assert auditor.diff(before, after) == []


def test_no_change_no_leak():
    auditor = ThreadsAuditor()
    assert auditor.diff(auditor.capture(), auditor.capture()) == []
