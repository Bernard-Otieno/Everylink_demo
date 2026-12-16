"""Small answers that rarely change (e.g. the first order date), kept in memory for a while.

Everything kept here is forgotten after any save, together with the menu badges.
"""
import time
from threading import Lock

_kept: dict[tuple, tuple[float, object]] = {}   # key -> (when fetched, answer)
_lock = Lock()


def remember(key: tuple, seconds: int, fetch):
    """The kept answer for `key` if it is younger than `seconds`; otherwise fetch() it now and keep it."""
    with _lock:
        hit = _kept.get(key)
    if hit and time.monotonic() - hit[0] < seconds:
        return hit[1]
    answer = fetch()
    with _lock:
        _kept[key] = (time.monotonic(), answer)
    return answer


def forget_kept() -> None:
    """Something was saved: fetch everything again next time."""
    with _lock:
        _kept.clear()