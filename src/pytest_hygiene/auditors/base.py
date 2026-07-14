"""Core abstractions for pytest-hygiene auditors.

An :class:`Auditor` knows how to take a cheap snapshot of one slice of global
process state (:meth:`Auditor.capture`) and to compare two snapshots
(:meth:`Auditor.diff`), yielding a list of :class:`Leak` records describing what
a test left dirty.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, List, Optional

#: Severity levels used by :class:`Leak`.
LEAK = "leak"
WARNING = "warning"
INFO = "info"

SEVERITIES = (LEAK, WARNING, INFO)


@dataclass
class Leak:
    """A single piece of global state a test failed to restore.

    Attributes:
        aspect: The auditor name that produced this record (e.g. ``"env"``).
        message: A human-readable, terminal-friendly description.
        severity: One of ``"leak"`` (a genuine isolation problem),
            ``"warning"`` (a softer smell, e.g. a daemon thread or use of the
            global RNG) or ``"info"`` (benign, e.g. a newly imported module).
            Only ``"leak"`` items trigger a failure under ``--hygiene-strict``
            and ``"warning"``/``"info"`` items are hidden unless
            ``--hygiene-verbose`` is set.
        detail: Optional structured payload. For suppressible leaks this is the
            *subject* string (env var name, module name, sys.path entry, thread
            name, handler type) that ``hygiene_allow`` patterns are matched
            against.
    """

    aspect: str
    message: str
    severity: str = LEAK
    detail: Optional[Any] = None


class Auditor(ABC):
    """Base class for a single slice of global-state auditing.

    Subclasses set :attr:`name` (the identifier used by ``--hygiene-aspects``
    and in the registry) and implement :meth:`capture` and :meth:`diff`.
    Snapshots must be cheap to take (plain dict/list copies) because
    :meth:`capture` runs twice for every test.
    """

    #: Short, stable identifier for this auditor.
    name: str = ""

    @abstractmethod
    def capture(self) -> Any:
        """Return a snapshot of the current global state for this aspect."""
        raise NotImplementedError

    @abstractmethod
    def diff(self, before: Any, after: Any) -> List[Leak]:
        """Compare two snapshots and return the leaks introduced between them."""
        raise NotImplementedError

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return f"<{type(self).__name__} name={self.name!r}>"
