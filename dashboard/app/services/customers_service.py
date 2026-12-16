import re
from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlencode

from ..session import User
from ..supabase import supabase
from .parallel import together
from .stats_service import short_date
from .today_service import DELIVERY_LABELS, DELIVERY_TONE, PAYMENT_TONE

PAGE_SIZE = 20

TABS = [  # key, label, which customers
    ("all", "All", lambda c: True),
    ("come_back", "Come back", lambda c: c["come_back"]),
    ("owes", "Owes money", lambda c: c["owes"]),
    ("to_check", "To check", lambda c: c["to_check"]),
    ("not_farmer", "Not a farmer", lambda c: c["not_farmer"]),
]

TAGS = [  # field, label, colour (same pills as the rest of the dashboard)
    ("owes", "Owes", "red"),
    ("to_check", "To check", "yellow"),
    ("come_back", "Come back", "green"),
    ("not_farmer", "Not a farmer", "gray"),
    ("also_rider", "Also a rider", "gray"),
    ("same_phone", "Shared phone", "gray"),
    ("no_phone", "No phone", "gray"),
]





@dataclass
class Filters:
    tab: str = "all"
    q: str = ""
    page: int = 1
    open_id: str = ""                                # the customer shown in the side panel

    def query(self, path: str = "/customers", **change) -> str:
        """A link to this page with some filters changed, e.g. f.query(tab="owes", page=1)."""
        values = {"tab": self.tab, "q": self.q, "page": self.page, "c": self.open_id}
        values.update({("c" if k == "open_id" else k): v for k, v in change.items()})
        kept = {k: v for k, v in values.items() if v not in ("", None) and not (k == "page" and v == 1)
                and not (k == "tab" and v == "all")}
        return path + ("?" + urlencode(kept) if kept else "")


@dataclass
class CustomersView:
    filters: Filters
    tabs: list[dict] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)
    total: int = 0
    first: int = 0
    last: int = 0
    has_prev: bool = False
    has_next: bool = False
    customer: dict | None = None                     # the open customer (side panel)
    orders: list[dict] = field(default_factory=list) # the open customer's orders
    same_phone: list[dict] = field(default_factory=list)   # other customers on the open customer's number
    milk_points: list[dict] = field(default_factory=list)  # for the panel's milk point list (editors)





def make_filters(tab: str | None, q: str | None, page: str | None, c: str | None) -> Filters:
    keys = [t[0] for t in TABS]
    try:
        n = max(1, int(page or 1))
    except ValueError:
        n = 1
    return Filters(tab=tab if tab in keys else "all", q=(q or "").strip()[:60], page=n, open_id=(c or "").strip()[:20])


def phone_key(phone: str | None) -> str | None:
    """The last 9 digits, as the database compares them (0712..., +254712..., 712... are the same)."""
    digits = re.sub(r"\D", "", phone or "")
    return digits[-9:] or None


def _matches(c: dict, q: str) -> bool:
    """Search on name, ID, milk point, route, rider and (for people who see them) phone."""
    if not q:
        return True
    hay = " ".join(str(c.get(k) or "") for k in ("name", "farmer_id", "milk_point", "route", "rider_name", "phone"))
    return q.lower() in hay.lower()


def _tags(c: dict) -> list[dict]:
    return [{"label": label, "tone": tone} for key, label, tone in TAGS if c.get(key)]



def _row(c: dict) -> dict:
    where = " · ".join(x for x in (c["farmer_id"], c.get("milk_point")) if x)
    last = date.fromisoformat(c["last_order"]) if c.get("last_order") else None
    return c | {"where": where, "last_label": short_date(last) if last else "—", "tags": _tags(c)}


def _facts(c: dict) -> str:
    """One plain line under the numbers, e.g. 'Ordered on 3 different days · last 26 Nov'."""
    if not c["orders"]:
        return "No orders yet."
    days = c["order_days"]
    line = f"Ordered on {days} different {'day' if days == 1 else 'days'} · last {c['last_label']}"
    if c["owes"]:
        line += f" · owes {c['owed']:,.0f} KES"
    return line



def load_customers(user: User, f: Filters) -> CustomersView:
    """Everything the Customers page needs, in one round of calls."""
    view = CustomersView(filters=f)
    calls = {"customers": lambda: supabase.select(user.token, "v_customers", "*", order="name")}
    if f.open_id:
        calls["orders"] = lambda: supabase.select(user.token, "v_customer_orders", "*", {"farmer_id": f.open_id},
                                                  order="order_date.desc,order_id.desc")
    if user.is_editor:
        calls["routes"] = lambda: supabase.select(user.token, "v_routes", "route_id,name,milk_points", order="name")
    got = together(**calls)
    everyone = [_row(c) for c in got["customers"]]

    # ---- tabs (counts follow the search) and the list
    searched = [c for c in everyone if _matches(c, f.q)]
    view.tabs = [{"key": k, "label": label, "count": sum(1 for c in searched if test(c)), "on": k == f.tab}
                 for k, label, test in TABS]
    test = dict((k, t) for k, _, t in TABS)[f.tab]
    shown = [c for c in searched if test(c)]
    view.total = len(shown)
    start = (f.page - 1) * PAGE_SIZE
    view.rows = shown[start:start + PAGE_SIZE]
    view.first, view.last = (start + 1 if view.rows else 0), start + len(view.rows)
    view.has_prev, view.has_next = f.page > 1, view.last < view.total

    # ---- the side panel
    if f.open_id:
        view.customer = next((c for c in everyone if c["farmer_id"] == f.open_id), None)
    if view.customer:
        c = view.customer
        c["facts"] = _facts(c)
        key = phone_key(c.get("phone")) if user.is_editor else None
        view.same_phone = [o for o in everyone if key and o["farmer_id"] != c["farmer_id"] and phone_key(o.get("phone")) == key]
        view.orders = [o | {"date_label": short_date(date.fromisoformat(o["order_date"])),
                            "delivery_label": DELIVERY_LABELS.get(o["status"], o["status"]),
                            "delivery_tone": DELIVERY_TONE.get(o["status"], "gray"),
                            "payment_tone": PAYMENT_TONE.get(o["payment_state"], "gray")}
                       for o in got.get("orders", [])]
    if user.is_editor:
        view.milk_points = [{"point_id": p["point_id"], "label": f"{p['name']} · {r['name']}"}
                            for r in got["routes"] for p in (r["milk_points"] or [])]
    return view

def save_customer(user: User, farmer_id: str, form: dict) -> None:
    """The side panel's Save. The database checks who may save and records every change."""
    check = form.get("phone_check") or None
    supabase.rpc(user.token, "save_customer", {
        "p_farmer_id": farmer_id,
        "p_name": " ".join((form.get("name") or "").split()),
        "p_phone": "".join((form.get("phone") or "").split()) or None,
        "p_note": (form.get("note") or "").strip() or None,
        "p_is_farmer": form.get("not_farmer") != "yes",
        "p_phone_check": check,
        "p_same_as": (form.get("same_as") or None) if check == "same_person" else None,
        "p_milk_point_id": form.get("milk_point_id") or None,
    })


