from dataclasses import dataclass, field

from ..session import User
from ..supabase import SupabaseError, supabase
from .parallel import together
from .today_service import today_eat

# status -> (pill text, pill colour, place in the table: problems first)
STATUS = {
    "short":       ("Negative balance", "red",    0),
    "reorder":     ("Reorder",          "yellow", 1),
    "not_stocked": ("Not stocked",      "gray",   2),
    "ok":          ("In stock",         "green",  3),
    "see_parent":  ("See {parent}",     "gray",   4),
}


def count(value) -> str:
    """7.000 -> '7', -7.5 -> '-7.5', None -> '—'."""
    if value is None:
        return "—"
    n = float(value)
    return str(int(n)) if n == int(n) else f"{n:.1f}"


@dataclass
class StockView:
    rows: list[dict] = field(default_factory=list)       # one per item, problems first
    alerts: dict = field(default_factory=dict)           # the three cards
    entries: list[dict] = field(default_factory=list)    # recent purchases / adjustments
    goods: list[dict] = field(default_factory=list)      # items for the forms (whole packs only)


def load_stock(user: User) -> StockView:
    """Everything the Stock page needs."""
    view = StockView()
    got = together(
        stock=lambda: supabase.select(user.token, "v_stock", "*"),
        alerts=lambda: supabase.select(user.token, "v_stock_alerts", "*"),
        entries=lambda: supabase.select(user.token, "v_stock_entries", "*", order="entry_date.desc,log_id.desc"),
    )

    # ---- 1. the table
    for r in got["stock"]:
        label, tone, rank = STATUS.get(r["status"], (r["status"], "gray", 9))
        view.rows.append({
            "good_id": r["good_id"], "item": r["item"], "sort": (rank, r["sort_order"] or 0),
            "available": count(r["available"]), "on_hand": count(r["on_hand"]),
            "undelivered": count(r["undelivered"]) if r["status"] != "see_parent" else "0",
            "reorder_level": r["reorder_level"], "short": r["status"] == "short",
            "label": label.format(parent=r["see_item"] or ""), "tone": tone,
            "editable": r["status"] != "see_parent",          # half bars / pieces follow the whole bar
        })
    view.rows.sort(key=lambda r: r["sort"])

    # ---- 2. the cards
    view.alerts = got["alerts"][0] if got["alerts"] else {}

    # ---- 3. recent entries, newest first
    view.entries = got["entries"][:20]

    # ---- 4. items for the forms + sidebar numbers
    view.goods = [{"good_id": r["good_id"], "item": r["item"]} for r in view.rows if r["editable"]]
    view.goods.sort(key=lambda g: g["item"])
    return view


def record_purchase(user: User, form: dict) -> str:
    """Stock bought + what was paid, saved together. Returns the new entry's ID."""
    return supabase.rpc(user.token, "record_purchase", {
        "p_good_id": form["good_id"], "p_quantity": int(form["quantity"]),
        "p_date": form.get("entry_date") or today_eat().isoformat(),
        "p_amount": float(form["amount"]), "p_mpesa_code": form.get("mpesa_code") or None,
        "p_paid_to": form.get("paid_to") or None, "p_expiry": form.get("expiry_date") or None,
    })


def adjust_stock(user: User, good_id: str, change: int, reason: str) -> str:
    """A counted difference (+ found, - lost or damaged). Returns the new entry's ID."""
    if not change:
        raise SupabaseError("Add how many to add (+) or take off (-).")
    if not reason.strip():
        raise SupabaseError("Please add a short reason, e.g. \"2 packets torn\".")
    rows = supabase.insert(user.token, "stock_log", {
        "entry_date": today_eat().isoformat(), "good_id": good_id,
        "entry_type": "adjustment", "quantity": change, "reason": reason,
    }, "log_id", reason=reason)
    return rows[0]["log_id"]


def set_reorder_level(user: User, good_id: str, level: int | None) -> bool:
    """'Reorder at' for one item. None = no threshold. False = not allowed."""
    rows = supabase.update(user.token, "goods", {"reorder_level": level}, {"good_id": good_id},
                           "good_id", reason="Reorder level changed")
    return bool(rows)


def undo_entry(user: User, log_id: str, reason: str) -> None:
    """Void a wrong entry; a purchase's payment is voided with it."""
    supabase.rpc(user.token, "void_stock_entry", {"p_log_id": log_id, "p_reason": reason})