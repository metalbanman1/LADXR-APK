"""Progress reporting for front-ends (the web UI shows a progress bar). Silent unless a callback is set."""
from typing import Callable, Optional

_callback: Optional[Callable[[int, str], None]] = None
_last = (-1, "")


def set_callback(callback: Optional[Callable[[int, str], None]]) -> None:
    global _callback, _last
    _callback = callback
    _last = (-1, "")


def report(percent: float, text: str) -> None:
    global _last
    if _callback is None:
        return
    value = (int(percent), text)
    if value != _last:
        _last = value
        _callback(value[0], text)
