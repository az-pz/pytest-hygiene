"""Auditor registry and selection helpers."""

from __future__ import annotations

from typing import Dict, List, Optional, Type

from .base import Auditor, Leak
from .cwd import CwdAuditor
from .env import EnvVarsAuditor
from .logging_state import LoggingAuditor
from .mock_patches import MockPatchAuditor
from .random_state import RandomStateAuditor
from .signal_handlers import SignalHandlersAuditor
from .sysmodules import SysModulesAuditor
from .syspath import SysPathAuditor
from .threads import ThreadsAuditor
from .warnings_filters import WarningsFilterAuditor

#: Registry mapping auditor name -> auditor class. The insertion order is the
#: default order used for ``--hygiene-aspects`` and in the terminal report.
ALL_AUDITORS: Dict[str, Type[Auditor]] = {
    EnvVarsAuditor.name: EnvVarsAuditor,
    CwdAuditor.name: CwdAuditor,
    SysPathAuditor.name: SysPathAuditor,
    SysModulesAuditor.name: SysModulesAuditor,
    WarningsFilterAuditor.name: WarningsFilterAuditor,
    LoggingAuditor.name: LoggingAuditor,
    ThreadsAuditor.name: ThreadsAuditor,
    RandomStateAuditor.name: RandomStateAuditor,
    MockPatchAuditor.name: MockPatchAuditor,
    SignalHandlersAuditor.name: SignalHandlersAuditor,
}

__all__ = [
    "ALL_AUDITORS",
    "Auditor",
    "Leak",
    "get_auditor_names",
    "build_auditors",
    "EnvVarsAuditor",
    "CwdAuditor",
    "SysPathAuditor",
    "SysModulesAuditor",
    "WarningsFilterAuditor",
    "LoggingAuditor",
    "ThreadsAuditor",
    "RandomStateAuditor",
    "MockPatchAuditor",
    "SignalHandlersAuditor",
]


def get_auditor_names() -> List[str]:
    """Return the names of all registered auditors, in default order."""
    return list(ALL_AUDITORS)


def build_auditors(names: Optional[List[str]] = None) -> List[Auditor]:
    """Instantiate the auditors identified by ``names``.

    Args:
        names: Auditor names to build, in the desired order. ``None`` selects
            every registered auditor. Unknown names are silently skipped;
            callers that want to report them should validate against
            :data:`ALL_AUDITORS` first.

    Returns:
        A list of freshly constructed :class:`Auditor` instances.
    """
    if names is None:
        names = get_auditor_names()
    return [ALL_AUDITORS[name]() for name in names if name in ALL_AUDITORS]
