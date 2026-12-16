import csv
import io
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..session import User
from ..supabase import supabase
from .kept import remember
from .parallel import together
from .today_service import today_eat

PERIODS = [("day", "Day"), ("week", "Week"), ("month", "Month"), ("year", "Year"), ("all", "All time"), ("custom", "Custom")]


def parse_date(value: str | None, fallback: date) -> date:
    """'2026-12-07' -> date; anything else -> fallback (a typo never breaks the page)."""
    try:
        return date.fromisoformat(value) if value else fallback
    except ValueError:
        return fallback


def period_range(key: str, anchor: date, today: date, first_day: date,
                 custom_from: date | None = None, custom_to: date | None = None) -> tuple[date, date]:
    """The full period that contains `anchor`: day, week (Mon-Sun), month, year, all time or a custom range."""
    if key == "day":
        return anchor, anchor
    if key == "week":
        start = anchor - timedelta(days=anchor.weekday())
        return start, start + timedelta(days=6)
    if key == "month":
        start = anchor.replace(day=1)
        return start, (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    if key == "year":
        return anchor.replace(month=1, day=1), anchor.replace(month=12, day=31)
    if key == "custom":
        start, end = sorted([custom_from or today, custom_to or today])    # swapped dates still work
        return start, end
    return first_day, today


def step(key: str, anchor: date, direction: int) -> date:
    """The ‹ › arrows: the same kind of period, one back (-1) or one forward (+1)."""
    if key == "day":
        return anchor + timedelta(days=direction)
    if key == "week":
        return anchor + timedelta(weeks=direction)
    if key == "month":
        months = anchor.year * 12 + anchor.month - 1 + direction
        return date(months // 12, months % 12 + 1, 1)
    if key == "year":
        return date(anchor.year + direction, 1, 1)
    return anchor


def period_label(key: str, start: date, end: date) -> str:
    """'Mon 7 Dec 2026', '7 – 13 Dec 2026', 'December 2026', '2026', 'All time'."""
    if key == "all":
        return "All time"
    if key == "year":
        return str(start.year)
    if key == "month":
        return f"{start:%B %Y}"
    if start == end:
        return f"{start:%a} {start.day} {start:%b %Y}"
    if (start.year, start.month) == (end.year, end.month):
        return f"{start.day} – {end.day} {end:%b %Y}"
    return f"{start.day} {start:%b} – {end.day} {end:%b %Y}"

def first_order_day(user: User, today: date) -> date:
    """The day of the very first order. Kept for 10 minutes (and forgotten after any save)."""
    def fetch():
        rows = supabase.select(user.token, "v_orders", "order_date", order="order_date", limit=1)
        return rows[0]["order_date"] if rows else None
    day = remember(("first_order_day", user.user_id), 600, fetch)
    return date.fromisoformat(day) if day else today


def previous_range(start: date, end: date) -> tuple[date, date]:
    """The same number of days just before, for the ↗ / ↘ comparisons."""
    days = (end - start).days + 1
    return start - timedelta(days=days), start - timedelta(days=1)


def change(now, before) -> dict | None:
    """% change vs the previous period. None when there is nothing to compare with."""
    if now is None or before in (None, 0):
        return None
    pct = round((float(now) - float(before)) / float(before) * 100, 1)
    return {"pct": abs(pct), "up": pct >= 0}


def short_date(value: str) -> str:
    """'2026-12-07' -> '7 Dec' (works on Windows too)."""
    d = date.fromisoformat(str(value)[:10])
    return f"{d.day} {d:%b}"


SERIES = ("sales", "margin", "orders")                    # the chart's three tabs


def group_days(days: list[dict]) -> tuple[list[dict], str]:
    """Too many days make a messy chart, so long periods are added up per week or per month.
    Up to 31 days: per day. Up to about 6 months: per week. Longer: per month."""
    rows = [{"day": date.fromisoformat(str(d["day"])[:10]),
             **{k: (float(d[k]) if d.get(k) is not None else None) for k in SERIES}} for d in days]
    if len(rows) <= 31:
        return [{"start": r["day"], "label": short_date(r["day"]), **{k: r[k] for k in SERIES}} for r in rows], "day"
    by_week = len(rows) <= 190
    groups: dict[date, dict] = {}
    for r in rows:
        key = r["day"] - timedelta(days=r["day"].weekday()) if by_week else r["day"].replace(day=1)
        g = groups.setdefault(key, {k: 0.0 for k in SERIES})
        for k in SERIES:
            g[k] = None if r[k] is None else g[k] + r[k]
    label = short_date if by_week else (lambda k: f"{k:%b}")
    return [{"start": k, "label": label(k), **v} for k, v in sorted(groups.items())], "week" if by_week else "month"


def nice_top(value: float, smallest: int = 1000) -> tuple[int, int]:
    """A round top for the chart and a round step: 6,000 in steps of 2,000, never 4,666."""
    value = max(value, smallest)
    for step in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 2500, 5000,
                 10000, 20000, 25000, 50000, 100000, 200000, 250000, 500000):
        if value / step <= 4:
            return int(-(-value // step) * step), step
    return int(value), int(value / 4)


def smooth(points: list[dict]) -> str:
    """A soft curve through the points (like the design), not sharp zig-zags."""
    if len(points) < 3:
        return " ".join(("L" if i else "M") + f'{p["x"]} {p["y"]}' for i, p in enumerate(points))
    d = f'M{points[0]["x"]} {points[0]["y"]}'
    for i in range(len(points) - 1):
        p0, p1, p2 = points[max(i - 1, 0)], points[i], points[i + 1]
        p3 = points[min(i + 2, len(points) - 1)]
        c1x, c1y = p1["x"] + (p2["x"] - p0["x"]) / 6, p1["y"] + (p2["y"] - p0["y"]) / 6
        c2x, c2y = p2["x"] - (p3["x"] - p1["x"]) / 6, p2["y"] - (p3["y"] - p1["y"]) / 6
        d += f' C{c1x:.1f} {c1y:.1f} {c2x:.1f} {c2y:.1f} {p2["x"]} {p2["y"]}'
    return d


def chart(days: list[dict], width: int = 720, height: int = 300) -> dict:
    """The main chart, drawn on the server (no chart library): one line per tab
    (Delivered sales, Margin, Orders) so the tabs switch without reloading."""
    left, right, top, bottom = 50, width - 20, 20, height - 30
    buckets, unit = group_days(days)
    n = len(buckets)
    step = (right - left) / (n - 1) if n > 1 else 0
    every = max(1, round(n / 8))                                   # about 8 labels, never crowded
    xs = [round(left + i * step, 1) for i in range(n)]
    unfinished = unit != "day" and n > 1 and today_eat() < (
        buckets[-1]["start"] + timedelta(days=6) if unit == "week"
        else (buckets[-1]["start"] + timedelta(days=32)).replace(day=1) - timedelta(days=1))
    labels = [{"x": xs[i], "text": b["label"]} for i, b in enumerate(buckets) if i % every == 0]
    series = {}
    for k in SERIES:
        if not buckets or buckets[0][k] is None:                   # margin hidden for this person
            continue
        top_value, step_value = nice_top(max(b[k] for b in buckets), 1000 if k != "orders" else 4)
        pts = []
        for i, b in enumerate(buckets):
            tip = b["label"] if unit != "week" else "Week of " + b["label"]
            if unfinished and i == n - 1:
                tip += " (so far)"
            value = f"{b[k]:,.0f} KES" if k != "orders" else f"{b[k]:,.0f} orders"
            pts.append({"x": xs[i], "y": round(bottom - b[k] / top_value * (bottom - top), 1), "tip": tip, "value": value})
        solid = pts[:-1] if unfinished else pts
        line = smooth(solid)
        series[k] = {
            "points": pts, "line": line,
            "last": f'M{pts[-2]["x"]} {pts[-2]["y"]} L{pts[-1]["x"]} {pts[-1]["y"]}' if unfinished else "",
            "area": f'{line} L{solid[-1]["x"]} {bottom} L{left} {bottom} Z' if solid else "",
            "grid": [{"y": round(bottom - v / top_value * (bottom - top), 1), "label": f"{v:,}"}
                     for v in range(0, top_value + 1, step_value)],
        }
    return {"series": series, "labels": labels, "xs": xs, "unit": unit,
            "width": width, "height": height, "bottom": bottom, "top": top}


@dataclass
class StatsView:
    key: str                                               # which tab: day / week / month / year / all / custom
    start: date
    end: date
    label: str = ""                                        # "7 – 13 Dec 2026"
    anchor: date | None = None                             # the day the period is built around
    prev_date: date | None = None                          # ‹ arrow (None = no arrow)
    next_date: date | None = None                          # › arrow (None = already at today)
    is_current: bool = True                                # False = looking at the past
    summary: dict = field(default_factory=dict)
    changes: dict = field(default_factory=dict)
    chart: dict = field(default_factory=dict)
    items: list = field(default_factory=list)
    weeks: list = field(default_factory=list)
    riders: list = field(default_factory=list)
    prefs: dict = field(default_factory=dict)


def load_stats(user: User, key: str, on: str | None = None,
               custom_from: str | None = None, custom_to: str | None = None) -> StatsView:
    """Everything the Statistics page needs for one period."""
    # ---- 1. which dates
    key = key if key in dict(PERIODS) else "week"
    today = today_eat()
    anchor = min(parse_date(on, today), today)                 # never in the future
    first_day = first_order_day(user, today)
    start, full_end = period_range(key, anchor, today, first_day,
                                   parse_date(custom_from, None), parse_date(custom_to, None))
    end = min(full_end, today)                                 # the current period stops at today
    p = {"p_from": start.isoformat(), "p_to": end.isoformat()}
    view = StatsView(key=key, start=start, end=end, label=period_label(key, start, full_end),
                     anchor=anchor, is_current=full_end >= today)
    if key in ("day", "week", "month", "year"):
        view.prev_date = step(key, anchor, -1)
        nxt = step(key, anchor, 1)
        view.next_date = nxt if period_range(key, nxt, today, first_day)[0] <= today else None

    # ---- the period's numbers, all at once
    calls = {
        "summary": lambda: supabase.rpc(user.token, "stats_summary", p),
        "by_day": lambda: supabase.rpc(user.token, "stats_by_day", p),
        "items": lambda: supabase.rpc(user.token, "stats_by_item", p),
        "issues": lambda: supabase.rpc(user.token, "stats_issues", p),
        "riders": lambda: supabase.rpc(user.token, "stats_by_rider", p),
        "prefs": lambda: supabase.select_range(user.token, "v_orders", "delivery_pref", "order_date",
                                               start.isoformat(), end.isoformat(), where={"status": "neq.cancelled"}),
    }
    if key != "all":                                   # nothing before "all time" to compare with
        ps, pe = previous_range(start, end)
        calls["before"] = lambda: supabase.rpc(user.token, "stats_summary", {"p_from": ps.isoformat(), "p_to": pe.isoformat()})
    got = together(**calls)

    # ---- 2. headline numbers + arrows vs the period before
    view.summary = (got["summary"] or [{}])[0]
    if key != "all":
        before = (got["before"] or [{}])[0]
        view.changes = {k: change(view.summary.get(k), before.get(k)) for k in ("orders", "customers", "avg_margin", "sales")}

    # ---- 3. chart (Delivered sales / Margin / Orders)
    view.chart = chart(got["by_day"] or [])

    # ---- 4. every item sold (most sold first; the two best sellers in dark) + what didn't sell
    all_items = got["items"] or []
    sold = [i for i in all_items if i["units"]]
    top_units = max([i["units"] for i in sold] + [1])
    view.items = [{**i, "bar": round(i["units"] / top_units * 100), "top": rank < 2} for rank, i in enumerate(sold)]
    view.unsold = [i["item"] for i in all_items if not i["units"]]
    view.total_units = sum(i["units"] for i in sold)

    # ---- 5. issues: the same checks as Today's check, for the whole period
    view.issues = (got["issues"] or [{}])[0]

    # ---- 6. riders, most orders first
    riders = sorted((r for r in (got["riders"] or []) if r["orders"]),
                    key=lambda r: r["orders"], reverse=True)[:5]
    top_orders = max([r["orders"] for r in riders] + [1])
    view.riders = [{**r, "bar": round(r["orders"] / top_orders * 100)} for r in riders]

    # ---- 7. delivery preference (cancelled left out)
    view.prefs = {"weekly": sum(o["delivery_pref"] == "weekly" for o in got["prefs"]),
                  "daily": sum(o["delivery_pref"] == "daily" for o in got["prefs"])}

    # ---- 8. sidebar numbers
    return view


def export_csv(user: User, key: str, on: str | None = None,
               custom_from: str | None = None, custom_to: str | None = None) -> tuple[str, str]:
    """The period's numbers as a CSV: summary first, then units by item. Margin only for those who may see money."""
    view = load_stats(user, key, on, custom_from, custom_to)
    s = view.summary
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Period", f"{view.start.isoformat()} to {view.end.isoformat()}"])
    for label, k in [("Delivered sales (KES)", "sales"), ("Average margin per order (KES)", "avg_margin"),
                     ("Orders", "orders"), ("Customers", "customers"), ("Paid (KES)", "paid"),
                     ("Items per order", "items_per_order"), ("Ordered by phone", "phone_orders"), ("Cancelled", "cancelled")]:
        w.writerow([label, "" if s.get(k) is None else s.get(k)])
    w.writerow([])
    w.writerow(["Item", "Units", "Sales (KES)", "Margin (KES)", "Share of units (%)"])
    for i in view.items:
        w.writerow([i["item"], i["units"], i["sales"], "" if i["margin"] is None else i["margin"], i["share_pct"]])
    return f"everylink-statistics-{view.start.isoformat()}-to-{view.end.isoformat()}.csv", out.getvalue()