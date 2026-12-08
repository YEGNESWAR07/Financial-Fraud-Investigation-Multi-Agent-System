"""Thread-safe in-process registry for live progress callbacks.

LangGraph checkpointers serialize workflow state, so state stores only a case
number. The callback itself stays in this module-level registry and is looked up
when a node finishes. Each registration carries a token so a late cleanup can
never remove a newer callback for the same case.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass
from typing import Any, Callable

Callback = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Registration:
    token: str
    callback: Callback


_lock = threading.RLock()
_callbacks: dict[str, Registration] = {}


def register(case_number: str, callback: Callback) -> str:
    """Register a live progress callback and return its removal token."""
    token = uuid.uuid4().hex
    with _lock:
        _callbacks[case_number] = Registration(token=token, callback=callback)
    return token


def unregister(case_number: str, token: str | None = None) -> bool:
    """Remove a callback, optionally only when the registration token matches."""
    with _lock:
        registration = _callbacks.get(case_number)
        if registration is None:
            return False
        if token is not None and registration.token != token:
            return False
        del _callbacks[case_number]
        return True


def is_active(case_number: str) -> bool:
    """Return whether a live invocation is already reporting progress."""
    with _lock:
        return case_number in _callbacks


def report(case_number: str, payload: dict[str, Any]) -> None:
    """Forward a completed-node payload to the registered callback, if any."""
    with _lock:
        registration = _callbacks.get(case_number)
        callback = registration.callback if registration is not None else None
    if callback is not None:
        callback(payload)
