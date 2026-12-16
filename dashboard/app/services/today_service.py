import csv
import io
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone

from ..session import User
from ..supabase import supabase
from .parallel import together

EAT = timezone(timedelta(hours=3))

DELIVERY_LABELS = {
    "preparing": "Preparing", "out_for_delivery": "On delivery", "delivered": "Delivered",
    "part_delivered": "Part-delivered", "not_delivered": "Issue", "returned": "Returned",
    "cancelled": "Cancelled",
}
# style guide: yellow = on delivery / pending, green = delivered, red = issues, gray = neutral
DELIVERY_TONE = {
    "preparing": "yellow", "out_for_delivery": "yellow", "delivered": "green",
    "part_delivered": "yellow", "not_delivered": "red", "returned": "gray", "cancelled": "gray",
}
# blue = paid / informational, red = issues and unrecorded payments
PAYMENT_TONE = {"paid": "blue", "short": "red", "over": "yellow", "not_recorded": "red", "cancelled": "gray"}
STATUS_CHOICES = ["preparing", "out_for_delivery", "delivered", "not_delivered", "returned", "cancelled"]
NEEDS_REASON = {"returned", "cancelled", "preparing"}


def today_eat() -> date:
    return datetime.now(EAT).date()


def parse_day(value: str | None) -> date:
    try:
        return date.fromisoformat(value) if value else today_eat()
    except ValueError:
        return today_eat()


@dataclass
class Row:
    order_id: str
    good_id: str
    driver: str
    customer: str
    phone: str | None
    paid_by: str
    product: str
    quantity: int
    revenue: float
    status: str
    rider_id: str | None
    locked: bool             # delivered / part-delivered / returned: changes need a reason
    delivery_label: str
    delivery_tone: str
    payment_label: str
    payment_tone: str
    has_code: bool
    amount_paid: float | None
    order_value: float
    can_edit: bool
    first_of_order: bool
    order_items: int
    flagged: bool


@dataclass
class DayView:
    day: date
    rows: list[Row] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    riders: list[dict] = field(default_factory=list)
    farmers: list[dict] = field(default_factory=list)
    goods: list[dict] = field(default_factory=list)
    loaded_at: datetime = field(default_factory=lambda: datetime.now(EAT))

    @property
    def is_today(self) -> bool:
        return self.day == today_eat()

    @property
    def prev_day(self) -> date:
        return self.day - timedelta(days=1)

    @property
    def next_day(self) -> date:
        return self.day + timedelta(days=1)


def _paid_by(r: dict) -> str:
    who = r.get("paid_by")
    name = r.get("paid_by_name")
    if who == "customer":
        return "Customer"
    if who == "rider":
        return f"Rider · {name}" if name else "Rider"
    if who == "other":
        return f"Other · {name}" if name else "Other"
    return "—"


def load_day(user: User, day: date) -> DayView:
    view = DayView(day=day)
    calls = {
        "rows": lambda: supabase.rpc(user.token, "day_orders", {"p_date": day.isoformat()}),
        "summary": lambda: supabase.rpc(user.token, "day_summary", {"p_date": day.isoformat()}),
    }
    if user.is_editor:   # lists for the "Add new order" form
        calls |= {
            "riders": lambda: supabase.select(user.token, "riders", "rider_id,name", {"is_voided": "false"}, order="name"),
            "farmers": lambda: supabase.select(user.token, "farmers", "farmer_id,name,phone", {"is_voided": "false"}, order="name"),
            "goods": lambda: supabase.select(user.token, "v_prices", "good_id,item,sell_price", order="sort_order"),
        }
    got = together(**calls)
    raw = got["rows"] or []
    counts: dict[str, int] = {}
    for r in raw:
        counts[r["order_id"]] = counts.get(r["order_id"], 0) + 1
    seen: set[str] = set()
    for r in raw:
        view.rows.append(Row(
            order_id=r["order_id"], good_id=r["good_id"], driver=r["rider_name"] or "—",
            customer=r["customer"], phone=r["phone"], paid_by=_paid_by(r), product=r["item"],
            quantity=r["quantity"], revenue=float(r["revenue"]),
            status=r["status"], rider_id=r["rider_id"],
            locked=r["status"] in ("delivered", "part_delivered", "returned"),
            delivery_label=DELIVERY_LABELS.get(r["status"], r["status"]),
            delivery_tone=DELIVERY_TONE.get(r["status"], "gray"),
            payment_label=r["payment_label"], payment_tone=PAYMENT_TONE.get(r["payment_state"], "gray"),
            has_code=bool(r["has_code"]), amount_paid=r["amount_paid"], order_value=float(r["order_value"]),
            can_edit=bool(r["can_edit"]) and user.is_editor,
            first_of_order=r["order_id"] not in seen, order_items=counts[r["order_id"]],
            flagged=bool(r["fix_flag"]),
        ))
        seen.add(r["order_id"])

    view.summary = got["summary"][0] if got["summary"] else {}
    if user.is_editor:
        view.riders, view.farmers, view.goods = got["riders"], got["farmers"], got["goods"]
    return view


# ------------------------------------------------------------------ changes
def create_order(user: User, form: dict) -> str:
    items = []
    for good_id, qty in zip(form.get("item_good", []), form.get("item_qty", [])):
        if good_id and qty and int(qty) > 0:
            items.append({"good_id": good_id, "quantity": int(qty)})
    amount = form.get("amount_paid")
    params = {
        "p_date": form["date"], "p_rider_id": form.get("rider_id") or None, "p_items": items,
        "p_farmer_id": form.get("farmer_id") or None, "p_new_farmer_name": form.get("new_farmer_name") or None,
        "p_phone": form.get("phone") or None, "p_source": form.get("source") or "card_photo",
        "p_paid_by": form.get("paid_by") or None, "p_paid_by_name": form.get("paid_by_name") or None,
        "p_amount_paid": float(amount) if amount else None, "p_mpesa_code": form.get("mpesa_code") or None,
    }
    return supabase.rpc(user.token, "create_order", params)


def change_quantity(user: User, order_id: str, good_id: str, quantity: int, reason: str | None) -> bool:
    if quantity < 1:
        return False
    rows = supabase.update(user.token, "order_lines", {"quantity": quantity},
                           {"order_id": order_id, "good_id": good_id}, "order_id", reason=reason)
    return bool(rows)


def change_rider(user: User, order_id: str, rider_id: str, reason: str | None = None) -> bool:
    """Driver dropdown (admins): move an order to another rider. False = not allowed."""
    rows = supabase.update(user.token, "orders", {"rider_id": rider_id}, {"order_id": order_id},
                           "order_id", reason=reason or None)
    return bool(rows)


def set_status(user: User, order_id: str, status: str, reason: str | None) -> None:
    supabase.rpc(user.token, "set_order_status",
                 {"p_order_id": order_id, "p_status": status, "p_reason": reason or None})


def record_payment(user: User, order_id: str, amount: float, code: str) -> None:
    supabase.rpc(user.token, "record_payment",
                 {"p_order_id": order_id, "p_amount_paid": amount, "p_mpesa_code": code})


def delete_order(user: User, order_id: str, reason: str | None, restore: bool = False) -> None:
    supabase.rpc(user.token, "void_record",
                 {"p_table": "orders", "p_id": order_id, "p_reason": reason or None, "p_restore": restore})


def export_csv(user: User, day: date) -> tuple[str, str]:
    """The day's table as a CSV file: (file name, contents). No M-Pesa codes."""
    view = load_day(user, day)
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Order", "Driver", "Customer", "Paid by", "Product", "Quantity",
                "Revenue (KES)", "Delivery", "Payment"])
    for r in view.rows:
        w.writerow([r.order_id, r.driver, r.customer, r.paid_by, r.product, r.quantity,
                    f"{r.revenue:.0f}", r.delivery_label, r.payment_label])
    return f"everylink-{day.isoformat()}.csv", out.getvalue()