import csv
import io
from urllib.parse import urlencode
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..session import User
from ..supabase import supabase
from .parallel import together
from .today_service import DELIVERY_LABELS, DELIVERY_TONE, PAYMENT_TONE, STATUS_CHOICES, _paid_by, today_eat

PAGE_SIZE = 50
# the edit panel's status list (part-delivered needs the item list, so it stays on Today's check)
STATUS_OPTIONS = [(s, DELIVERY_LABELS[s]) for s in STATUS_CHOICES]

# tab key -> (label, does this order belong in the tab?)
TABS = {
    "all":           ("All",               lambda o: True),
    "not_delivered": ("Not delivered yet", lambda o: o["status"] in ("preparing", "out_for_delivery", "not_delivered")),
    "delivered":     ("Delivered",         lambda o: o["status"] in ("delivered", "part_delivered")),
    "issues":        ("Payment issues",    lambda o: bool(o["payment_issue"])),
    "cancelled":     ("Cancelled",         lambda o: o["status"] == "cancelled"),
}


@dataclass
class Filters:
    tab: str = "all"
    rider: str = ""                  # "" = all drivers
    start: date | None = None
    end: date | None = None
    q: str = ""
    page: int = 1

    def query(self, path: str = "/orders", **change) -> str:
        """The page address with some filters changed (tabs, paging, rider)."""
        f = {"tab": self.tab, "rider": self.rider, "from": self.start.isoformat(), "to": self.end.isoformat(),
             "q": self.q, "page": self.page} | change
        return path + "?" + urlencode({k: v for k, v in f.items() if v not in ("", None, 1, "all")})


def make_filters(tab: str | None, rider: str | None, start: str | None, end: str | None,
                 q: str | None, page: str | None) -> Filters:
    """Reads the address bar. Opens on this week (Monday to Sunday)."""
    monday = today_eat() - timedelta(days=today_eat().weekday())
    try:
        s = date.fromisoformat(start) if start else monday
        e = date.fromisoformat(end) if end else monday + timedelta(days=6)
    except ValueError:
        s, e = monday, monday + timedelta(days=6)
    if e < s:
        s, e = e, s
    try:
        p = max(int(page or 1), 1)
    except ValueError:
        p = 1
    return Filters(tab=tab if tab in TABS else "all", rider=rider or "", start=s, end=e,
                   q=(q or "").strip(), page=p)


@dataclass
class OrdersView:
    filters: Filters
    rows: list[dict] = field(default_factory=list)       # this page only
    total: int = 0                                       # rows in the tab, all pages
    tabs: list[dict] = field(default_factory=list)       # label + count per tab
    riders: list[dict] = field(default_factory=list)
    first: int = 0
    last: int = 0
    has_prev: bool = False
    has_next: bool = False
    any_orders: bool = False                             # anything at all in the period, before search


def _matches(o: dict, f: Filters) -> bool:
    """Search box + driver dropdown (the tab is applied separately, for the tab counts)."""
    if f.rider and o["rider_id"] != f.rider:
        return False
    if f.q:
        text = " ".join(str(o.get(k) or "") for k in
                        ("order_id", "farmer_id", "farmer_name", "mpesa_name", "phone_on_order", "items_summary", "rider_name"))
        return f.q.lower() in text.lower()
    return True


def _row(o: dict) -> dict:
    """One order, ready for the table and its edit panel."""
    return o | {
        "number": "#" + o["order_id"].split("-")[-1],
        "date_label": f"{date.fromisoformat(o['order_date']).day} {date.fromisoformat(o['order_date']):%b}",
        "delivery_label": DELIVERY_LABELS.get(o["status"], o["status"]),
        "delivery_tone": DELIVERY_TONE.get(o["status"], "gray"),
        "payment_tone": PAYMENT_TONE.get(o["payment_state"], "gray"),
        "paid_by_label": _paid_by(o),
        "locked": o["status"] in ("delivered", "part_delivered", "returned"),
    }


def _period(user: User, f: Filters) -> list[dict]:
    """Every order in the chosen dates, newest first."""
    return supabase.select_range(user.token, "v_orders", "*", "order_date",
                                 f.start.isoformat(), f.end.isoformat(), order="order_date.desc,order_id.desc")


def _filtered(user: User, f: Filters, period: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """(orders in the period after search + driver, orders in the period)."""
    period = _period(user, f) if period is None else period
    return [o for o in period if _matches(o, f)], period


def load_orders(user: User, f: Filters) -> OrdersView:
    """Everything the Orders page needs."""
    view = OrdersView(filters=f)
    got = together(
        period=lambda: _period(user, f),
        riders=lambda: supabase.select(user.token, "riders", "rider_id,name"),
    )
    matching, period = _filtered(user, f, got["period"])
    view.any_orders = bool(period)

    # ---- tabs: each count uses every filter except its own tab
    view.tabs = [{"key": k, "label": label, "count": sum(1 for o in matching if test(o)), "on": k == f.tab}
                 for k, (label, test) in TABS.items()]

    # ---- this tab, this page
    in_tab = [o for o in matching if TABS[f.tab][1](o)]
    view.total = len(in_tab)
    pages = max((view.total + PAGE_SIZE - 1) // PAGE_SIZE, 1)
    f.page = min(f.page, pages)
    start = (f.page - 1) * PAGE_SIZE
    view.rows = [_row(o) for o in in_tab[start:start + PAGE_SIZE]]
    view.first, view.last = (start + 1 if view.rows else 0), start + len(view.rows)
    view.has_prev, view.has_next = f.page > 1, f.page < pages

    # ---- driver dropdown + sidebar numbers
    view.riders = sorted(got["riders"], key=lambda r: r["name"])
    return view


def save_order(user: User, order_id: str, form: dict) -> None:
    """The edit panel. The database checks everything, including 'someone else changed it'."""
    amount = (form.get("amount_paid") or "").strip()
    supabase.rpc(user.token, "save_order", {
        "p_order_id": order_id, "p_version": int(form["version"]),
        "p_status": form.get("status") if user.is_admin else None,     # status: admins only
        "p_amount_paid": float(amount) if amount else None,             # blank = Not recorded
        "p_mpesa_code": form.get("mpesa_code") or None,
        "p_paid_by": form.get("paid_by") or None,
        "p_paid_by_name": form.get("paid_by_name") or None,
        "p_shortfall_type": form.get("shortfall_type") or None,
        "p_note": form.get("note") or None,
        "p_reason": form.get("reason") or None,
    })


def export_csv(user: User, f: Filters) -> tuple[str, str]:
    """Every order in the current tab + filters (all pages), with full phone numbers."""
    matching, _ = _filtered(user, f)
    rows = [o for o in matching if TABS[f.tab][1](o)]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Order", "Date", "Driver", "Customer", "Customer ID", "M-Pesa name", "Phone", "Items",
                "Value (KES)", "Received (KES)", "Payment", "Paid by", "Delivery", "Note"])
    for o in rows:
        r = _row(o)
        w.writerow([o["order_id"], o["order_date"], o["rider_name"] or "", o["farmer_name"], o["farmer_id"],
                    o["mpesa_name"], o["phone_on_order"] or "", o["items_summary"] or "",
                    f"{o['order_value']:.0f}", "" if o["amount_paid"] is None else f"{o['amount_paid']:.0f}",
                    o["payment_label"], r["paid_by_label"], r["delivery_label"], o["note"] or ""])
    return f"everylink-orders-{f.start}-to-{f.end}.csv", out.getvalue()