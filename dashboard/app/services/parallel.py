"""Run a page's database calls at the same time instead of one after another."""
from concurrent.futures import Future, ThreadPoolExecutor
from contextvars import copy_context

_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="db")


def later(call) -> Future:
    """Start one call in the background now; ask for its answer with .result() when needed."""
    return _pool.submit(copy_context().run, call)


def together(**calls) -> dict:
    """together(stock=lambda: ..., alerts=lambda: ...) -> {"stock": ..., "alerts": ...}

    Starts every call at once and waits for all of them. If one fails, its error is raised
    here, just as if the calls had run one by one.
    """
    started = {name: later(call) for name, call in calls.items()}
    return {name: job.result() for name, job in started.items()}