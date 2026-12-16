import time
from concurrent.futures import Future
from threading import Lock

from ..session import User
from ..supabase import SupabaseError, supabase
from .parallel import later
from .kept import forget_kept

KEEP_FOR = 30                                   # seconds
_kept: dict[str, tuple[float, dict]] = {}       # user_id -> (when counted, counts)
_coming: dict[str, Future] = {}                 # user_id -> count running in the background
_round = 0                                      # goes up after every save; older counts are not kept
_lock = Lock()


def _fresh(user_id: str) -> dict | None:
    kept = _kept.get(user_id)
    return kept[1] if kept and time.monotonic() - kept[0] < KEEP_FOR else None


def _count(user: User, started_in: int) -> dict:
    """Count now. A failed count shows no badges rather than breaking the page."""
    try:
        rows = supabase.select(user.token, "v_nav_counts", "*")
        counts = rows[0] if rows else {}
    except SupabaseError:
        counts = {}
    with _lock:
        _coming.pop(user.user_id, None)
        if started_in == _round:                # nothing was saved while we counted
            _kept[user.user_id] = (time.monotonic(), counts)
    return counts


def start_counting(user: User) -> None:
    """Begin counting this person's badges in the background, unless we have recent numbers."""
    with _lock:
        if _fresh(user.user_id) is not None or user.user_id in _coming:
            return
        _coming[user.user_id] = later(lambda r=_round: _count(user, r))


def nav_counts(user: User) -> dict:
    """This person's badge numbers (used by the sidebar on every page)."""
    with _lock:
        counts, job, r = _fresh(user.user_id), _coming.get(user.user_id), _round
    if counts is not None:
        return counts
    return job.result() if job else _count(user, r)


def forget_nav_counts() -> None:
    """Something was saved: everyone's badges are counted again on their next page."""
    global _round
    with _lock:
        _kept.clear()
        _round += 1


def setup_nav_cache(app) -> None:
    """After every save (any POST), forget the kept numbers."""
    @app.middleware("http")
    async def fresh_after_save(request, call_next):
        response = await call_next(request)
        if request.method == "POST":
            forget_nav_counts()
            forget_kept()
        return response