"""Messages after a save: the dark 'Saved' toast (with Undo for admins) and its Undo button."""
import re
from fastapi import Request

from ..session import User, flash
from ..supabase import SupabaseError, supabase



MPESA = ["mpesa_code", "mpesa_codes"]

# "Not saved" messages that belong to one field: (words in the error, the field names it can have, fix buttons)
FIELD_RULES = [
    (r"Code \S+ is already on (?P<order>ORD-\d+)", MPESA, ["open", "clear"]),
    (r"M-Pesa code \S+ is already (used|recorded)", MPESA, ["clear"]),
    (r"already recorded as other money in", MPESA, ["clear"]),
    (r"does not look like an M-Pesa code", MPESA, ["clear"]),
    (r"Add the M-Pesa code first", MPESA, []),
    (r"short: choose", ["shortfall_type"], ["still_owed", "discount"]),
    (r"reason", ["reason"], []),
    (r"amount received", ["amount_paid"], []),
    (r"prices must be numbers", ["sell", "buy"], []),
    (r"new price can apply from", ["applies_from"], []),
    (r"Give the customer a name", ["name", "new_farmer_name"], []),
    (r"same phone number", ["same_as", "phone"], []),
    (r"purchase date cannot be in the future", ["entry_date"], []),
    (r"Reorder level must be", ["level"], []),
]
NOT_KEPT = {"csrf", "back", "version", "password"}   # never sent back to the page





# records an admin can undo from the toast (the database checks the rest)
UNDO_TABLES = {"orders", "farmers", "riders", "goods", "stock_log", "routes", "route_riders", "milk_points"}

def saved(request: Request, user: User, text: str, table: str | None = None, record_id: str | None = None) -> None:
    """'Saved' toast. Admins also get Undo, which puts the record back as it was before this save."""
    undo = None
    if user.is_admin and table in UNDO_TABLES and record_id:
        undo = {"action": "/undo", "fields": {"table": table, "record_id": record_id}}
    flash(request, text, "ok", undo)

def undo_save(user: User, table: str, record_id: str) -> int:
    """Undo button: reverses every field of the last save (admins, within 10 minutes)."""
    if table not in UNDO_TABLES:
        raise SupabaseError("That can't be undone here.")
    return supabase.rpc(user.token, "undo_save", {"p_table": table, "p_id": record_id})

def safe_back(back: str) -> str:
    """Only go back to a page on this site."""
    return back if back.startswith("/") and not back.startswith("//") else "/today"


def field_for(text: str) -> dict | None:
    """Which field a 'not saved' message belongs to, and the buttons that fix it."""
    for pattern, fields, fix_names in FIELD_RULES:
        found = re.search(pattern, text, re.IGNORECASE)
        if not found:
            continue
        fixes = []
        for name in fix_names:
            if name == "open":
                order = found.group("order")
                fixes.append({"label": f"Open {order}", "href": f"/orders?q={order}&open={order}"})
            elif name == "clear":
                fixes.append({"label": "Clear the code", "clear": True})
            elif name == "still_owed":
                fixes.append({"label": "Still owed", "set": "still_owed"})
            elif name == "discount":
                fixes.append({"label": "Discount", "set": "discount"})
        return {"fields": fields, "fixes": fixes}
    return None
def typed(request: Request) -> dict:
    """What was typed in the form (FastAPI has already read it), minus hidden and secret fields."""
    form = getattr(request, "_form", None) or {}
    return {k: v for k, v in form.items() if k not in NOT_KEPT and isinstance(v, str)}

def not_saved(request: Request, error: Exception | str) -> None:
    """Refused save. The red message shows at the field that needs fixing, with what was typed put back.
    If no field matches, it stays at the top of the page."""
    text = str(error)
    flash(request, text, "error")
    at = field_for(text)
    if at:
        request.session["flash"]["at"] = at | {"action": request.url.path, "message": text, "values": typed(request)}



