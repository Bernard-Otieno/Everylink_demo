from dataclasses import dataclass, field
from datetime import date, timedelta

from ..session import User
from ..supabase import supabase
from .parallel import together
from .stats_service import PERIODS, parse_date, period_label, period_range, short_date, step
from .today_service import today_eat


@dataclass
class RidersView:
    key: str
    start: date
    end: date
    label: str = ""
    anchor: date | None = None
    prev_date: date | None = None
    next_date: date | None = None
    is_current: bool = True
    unit: str = "day"                                  # bar = day, week or month
    buckets: list[dict] = field(default_factory=list)  # [{start, label, running}] shared by every chart
    cards: list[dict] = field(default_factory=list)
    waiting: list[dict] = field(default_factory=list)  # orders with no rider yet (each one links to its order)
    grid: list[dict] = field(default_factory=list)     # one row per rider for the week grid
    totals: list[int] = field(default_factory=list)    # "All riders" row
    grid_max: int = 1


def _buckets(start: date, end: date, today: date) -> tuple[list[dict], str]:
    """The bars for the period: per day up to 31 days, per week up to ~6 months, else per month.
    The bucket that is still going on today is marked 'running'."""
    days = (end - start).days + 1
    if days <= 31:
        unit, first = "day", start
    elif days <= 190:
        unit, first = "week", start - timedelta(days=start.weekday())
    else:
        unit, first = "month", start.replace(day=1)
    out, d = [], first
    while d <= end:
        if unit == "day":
            nxt, label = d + timedelta(days=1), short_date(d)
        elif unit == "week":
            nxt, label = d + timedelta(days=7), short_date(d)
        else:
            nxt, label = (d + timedelta(days=32)).replace(day=1), f"{d:%b}"
        out.append({"start": d, "label": label, "running": d <= today < nxt, "future": d > today})
        d = nxt
    return out, unit


def _bucket_index(day: date, buckets: list[dict]) -> int:
    """Which bar a day belongs to."""
    i = 0
    for k, b in enumerate(buckets):
        if b["start"] <= day:
            i = k
    return i


def _waiting_link(o: dict) -> dict:
    """One order with no rider, with a link to it on Today's check (where the Driver dropdown is)."""
    d = o["order_date"]
    return o | {"date_label": short_date(date.fromisoformat(d)),
                "href": f"/today?date={d}#{o['order_id']}"}


def load_riders(user: User, key: str, on: str | None = None,
                custom_from: str | None = None, custom_to: str | None = None) -> RidersView:
    """Everything the Riders page needs for one period (the same period picker as Statistics)."""
    # ---- 1. which dates
    key = key if key in dict(PERIODS) else "week"
    today = today_eat()
    anchor = min(parse_date(on, today), today)
    everyone = supabase.rpc(user.token, "rider_stats", {"p_from": None, "p_to": None}) or []
    first_day = min((date.fromisoformat(r["first_order"]) for r in everyone if r["first_order"]), default=today)
    start, full_end = period_range(key, anchor, today, first_day,
                                   parse_date(custom_from, None), parse_date(custom_to, None))
    end = min(full_end, today)
    view = RidersView(key=key, start=start, end=end, label=period_label(key, start, full_end),
                      anchor=anchor, is_current=full_end >= today)
    if key in ("day", "week", "month", "year"):
        view.prev_date = step(key, anchor, -1)
        nxt = step(key, anchor, 1)
        view.next_date = nxt if period_range(key, nxt, today, first_day)[0] <= today else None

    # ---- the period's numbers, both at once
    p = {"p_from": start.isoformat(), "p_to": end.isoformat()}
    got = together(
        days=lambda: supabase.rpc(user.token, "rider_days", p),
        stats=lambda: supabase.rpc(user.token, "rider_stats", p),
    )

    # ---- 2. orders per rider per bar
    view.buckets, view.unit = _buckets(start, full_end if key != "all" else end, today)   # whole period, future bars empty
    per_rider: dict[str | None, list[int]] = {}
    for d in got["days"] or []:
        counts = per_rider.setdefault(d["rider_id"], [0] * len(view.buckets))
        counts[_bucket_index(date.fromisoformat(d["day"]), view.buckets)] += int(d["orders"])
    if per_rider.get(None):                            # orders with no rider: list them so each can be opened
        view.waiting = [_waiting_link(o) for o in supabase.select_range(
            user.token, "v_orders", "order_id,order_date,farmer_name,rider_id,status", "order_date",
            start.isoformat(), end.isoformat(), order="order_date,order_id")
            if o["rider_id"] is None and o["status"] != "cancelled"]

    # ---- 3. one card per rider
    stats = got["stats"] or []
    for r in stats:
        counts = per_rider.get(r["rider_id"], [0] * len(view.buckets))
        top = max(counts, default=0) or 1
        first = date.fromisoformat(r["first_order"]) if r["first_order"] else None
        view.cards.append(r | {
            "first_label": f"First order {first.day} {first:%b %Y}" if first else "No orders yet",
            "bars": [{"n": n, "h": round(100 * n / top), "label": b["label"], "running": b["running"], "future": b["future"]}
                     for n, b in zip(counts, view.buckets)],
        })

    # ---- 4. the week grid: riders with orders in the period, plus a total row
    rows = [{"name": c["name"], "retired": c["retired"], "counts": per_rider.get(c["rider_id"], [])}
            for c in view.cards if c["orders"]]
    view.grid = [r | {"total": sum(r["counts"])} for r in rows]
    view.totals = [sum(col) for col in zip(*(r["counts"] for r in view.grid))] if view.grid else []
    view.grid_max = max((n for r in view.grid for n in r["counts"]), default=1) or 1

    return view


def save_rider(user: User, rider_id: str | None, name: str, phone: str) -> str:
    """'Add New Rider' (no ID) or 'Edit' (with ID). Returns the rider's ID. Admins only (Step 5)."""
    values = {"name": " ".join(name.split()), "phone": "".join(phone.split()) or None}
    if not values["name"]:
        raise ValueError("Add the rider's name.")
    if rider_id:
        rows = supabase.update(user.token, "riders", values, {"rider_id": rider_id}, "rider_id",
                               reason="Rider details changed")
    else:
        rows = supabase.insert(user.token, "riders", values, "rider_id", reason="New rider")
    if not rows:
        raise ValueError("Only an admin can change riders.")
    return rows[0]["rider_id"]


def retire_rider(user: User, rider_id: str, reason: str, back: bool = False) -> None:
    """Retire (hide from new orders, keep history) or bring back a rider. A reason is required."""
    supabase.rpc(user.token, "void_record",
                 {"p_table": "riders", "p_id": rider_id, "p_reason": reason, "p_restore": back})