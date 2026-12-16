import csv
import io
from dataclasses import dataclass, field
from datetime import date

from ..session import User
from ..supabase import supabase
from .parallel import together

# sort key -> (tab label, how to sort the price list)
SORTS = {
    "group":   ("Group",         None),                                   # price-list order, in groups
    "margin":  ("Margin (KES)",  lambda r: -(r["margin"] or 0)),
    "percent": ("Margin %",      lambda r: -(r["margin_pct"] or 0)),
    "selling": ("Selling price", lambda r: -(r["sell"] or 0)),
}


def money(value) -> str:
    """160.0 -> '160', 42.5 -> '42.5', None -> '—'."""
    if value is None:
        return "—"
    n = float(value)
    return f"{n:,.0f}" if n == int(n) else f"{n:,.1f}"


@dataclass
class PricesView:
    sort: str = "group"
    groups: list[dict] = field(default_factory=list)       # [{name, rows}] (one group unless sorted by group)
    cards: dict = field(default_factory=dict)              # the three cards (money roles only)
    margin_bars: list[dict] = field(default_factory=list)  # "Margin per item" chart
    price_bars: list[dict] = field(default_factory=list)   # "Buying vs selling" chart
    log: list[dict] = field(default_factory=list)          # recent price changes
    items: list[dict] = field(default_factory=list)        # the "Change a price" dropdown
    count: int = 0
    goods: int = 0                                         # number of product groups


def _note(r: dict, stock: dict, sold: int) -> tuple[str, str]:
    """The small grey/orange/red line under an item name: (text, tone)."""
    s = stock.get(r["good_id"]) or {}
    if s.get("status") == "short":
        return f"Stock tab shows {money(s['available'])}", "red"
    if s.get("status") == "not_stocked":
        return "Never bought yet", ""
    if s.get("status") == "see_parent":                # half bar / piece: counted with the whole bar
        return "", ""
    if sold == 0 and (s.get("on_hand") or 0) > 0:
        return "In stock, none sold", "orange"
    return "", ""


def _size_of(item: str, group: str) -> str:
    """'Bar soap 1 kg bar' in the 'Bar soap' group -> '1 kg bar' (keeps table cells short)."""
    return item[len(group):].strip() if group and item.startswith(group) else item


def _next_change(p: dict) -> str:
    """'→ 175 from 20 Dec' when a new price is already scheduled."""
    if not p.get("next_change_on"):
        return ""
    d = date.fromisoformat(p["next_change_on"])
    return f"→ {money(p['next_sell_price'])} from {d.day} {d:%b}"


def load_prices(user: User, sort: str) -> PricesView:
    """Everything the Prices page needs."""
    view = PricesView(sort=sort if sort in SORTS else "group")
    calls = {
        "prices": lambda: supabase.select(user.token, "v_prices", "*", order="sort_order"),
        "sold": lambda: supabase.rpc(user.token, "stats_by_item", {"p_from": None, "p_to": None}),
        "stock": lambda: supabase.select(user.token, "v_stock", "good_id,status,on_hand,available,see_item"),
        "goods": lambda: supabase.select(user.token, "goods", "good_id,name,size"),
        "log": lambda: supabase.select(user.token, "v_price_log", "*", order="entered_at.desc"),
    }
    if user.can_see_money:
        calls["summary"] = lambda: supabase.rpc(user.token, "stats_summary", {"p_from": None, "p_to": None})
    got = together(**calls)
    prices = got["prices"]
    sold = {s["good_id"]: s for s in got["sold"]}
    stock = {s["good_id"]: s for s in got["stock"]}
    names = {g["good_id"]: g["name"] for g in got["goods"]}

    # ---- 1. one row per item
    rows = []
    for p in prices:
        sell, buy = p["sell_price"], p["buy_price"]
        units = int((sold.get(p["good_id"]) or {}).get("units") or 0)
        s = stock.get(p["good_id"]) or {}
        note, tone = _note(p, stock, units)
        margin = (sell - buy) if (sell is not None and buy is not None) else None
        rows.append({
            "good_id": p["good_id"], "item": p["item"], "group": names.get(p["good_id"], p["item"]),
            "short_name": _size_of(p["item"], names.get(p["good_id"], "")),
            "sell": sell, "buy": buy, "margin": margin,
            "margin_pct": float(p["margin_pct"]) if p["margin_pct"] is not None else None,
            "sell_label": money(sell), "buy_label": money(buy), "margin_label": money(margin),
            "pct_label": f"{float(p['margin_pct']):.1f}%" if p["margin_pct"] is not None else "—",
            "buy_share": round(100 * buy / sell) if (sell and buy is not None) else 0,   # dark part of the bar
            "sold": units, "sold_label": str(units) if units else "—",
            "stock_label": "See " + _size_of(s.get("see_item") or "", names.get(p["good_id"], "")) if s.get("status") == "see_parent"
                           else ("—" if s.get("status") == "not_stocked" else money(s.get("available"))),
            "short": s.get("status") == "short",
            "note": note, "note_tone": tone,
            "next": _next_change(p),
        })
    view.count = len(rows)
    view.goods = len({r["group"] for r in rows})
    view.items = [{"good_id": r["good_id"], "item": r["item"], "sell": r["sell"], "buy": r["buy"]} for r in rows]

    # ---- 2. price list: in groups, or one sorted list
    if view.sort == "group":
        by_name: dict[str, list] = {}                  # in order of first appearance
        for r in rows:
            by_name.setdefault(r["group"], []).append(r)
        view.groups = [{"name": name, "rows": items} for name, items in by_name.items()]
    else:
        view.groups = [{"name": "", "rows": sorted(rows, key=SORTS[view.sort][1])}]

    # ---- 3. cards + charts: only for people who may see buying prices
    if user.can_see_money:
        summary = got["summary"][0] if got["summary"] else {}
        top = max(sold.values(), key=lambda s: s["margin"] or 0, default=None)
        priced = [r for r in rows if r["margin_pct"] is not None and (r["buy"] or 0) > 0]
        thin = min(priced, key=lambda r: r["margin_pct"], default=None)
        view.cards = {
            "margin_pct": summary.get("margin_pct"),
            "top_item": top["item"] if top and top["margin"] else "—",
            "thin_item": thin["item"] if thin else "—", "thin_pct": f"{thin['margin_pct']:.1f}" if thin else "",
        }
        top_margin = max((r["margin"] or 0 for r in rows), default=0) or 1
        view.margin_bars = [r | {"w": round(100 * (r["margin"] or 0) / top_margin)}
                            for r in sorted(rows, key=lambda r: -(r["margin"] or 0))]
        top_sell = max((r["sell"] or 0 for r in rows), default=0) or 1
        view.price_bars = [r | {"w": round(100 * (r["sell"] or 0) / top_sell)}
                           for r in sorted(rows, key=lambda r: -(r["sell"] or 0))]

    # ---- 4. recent changes + sidebar numbers
    view.log = [p | {"sell_label": money(p["sell_price"]), "buy_label": money(p["buy_price"])}
                for p in got["log"][:15]]
    return view


def set_price(user: User, form: dict) -> str:
    """'Change a price'. Returns the price ID. 'replace' = yes, overwrite the one already on that date."""
    return supabase.rpc(user.token, "set_price", {
        "p_good_id": form["good_id"], "p_sell": float(form["sell"]), "p_buy": float(form["buy"]),
        "p_from": form["applies_from"], "p_note": form.get("note") or None,
        "p_replace": form.get("replace") == "yes",
    })


def export_csv(user: User) -> tuple[str, str]:
    """Today's price list. Buying prices and margins are blank for people who may not see them."""
    view = load_prices(user, "group")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Item", "Selling (KES)", "Buying (KES)", "Margin (KES)", "Margin %", "Sold in pilot", "Next change"])
    for g in view.groups:
        for r in g["rows"]:
            w.writerow([r["item"], money(r["sell"]), "" if r["buy"] is None else money(r["buy"]),
                        "" if r["margin"] is None else money(r["margin"]),
                        "" if r["margin_pct"] is None else f"{r['margin_pct']:.1f}", r["sold"], r["next"]])
    return "everylink-prices.csv", out.getvalue()