"""pytest-hygiene: audit test isolation and report the global state each test leaks.

Public API:
    - :class:`Auditor` / :class:`Leak` — the auditor protocol.
    - :data:`ALL_AUDITORS` — registry of built-in auditors keyed by name.
    - :func:`build_auditors` — instantiate auditors by name.
"""

from __future__ import annotations

from .auditors import ALL_AUDITORS, build_auditors, get_auditor_names
from .auditors.base import INFO, LEAK, WARNING, Auditor, Leak

__all__ = [
    "__version__",
    "Auditor",
    "Leak",
    "LEAK",
    "WARNING",
    "INFO",
    "ALL_AUDITORS",
    "build_auditors",
    "get_auditor_names",
]

__version__ = "0.0.1"
