"""Orders page: thin routes. Read the address bar or form -> call the service -> show or go back."""
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse, Response

from ..services import orders_service as svc
from ..services.today_service import EAT, today_eat
from ..services.messages import saved, not_saved
from ..session import User, check_csrf, csrf_token, flash, pop_flash, require_admin, require_editor, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


@router.get("/orders")
def orders_page(request: Request, tab: str | None = None, rider: str | None = None,
                start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"),
                q: str | None = None, page: str | None = None, open: str | None = None,
                user: User = Depends(require_user)):
    """The orders table with tabs, driver, dates, search and pages."""
    f = svc.make_filters(tab, rider, start, end, q, page)
    error = None
    try:
        view = svc.load_orders(user, f)
    except SupabaseError as e:
        view, error = svc.OrdersView(filters=f), str(e)
    draft = request.session.pop("order_draft", None)       # what was typed before a refused save
    return templates.TemplateResponse(request, "orders.html", {
        "user": user, "view": view, "f": f, "status_options": svc.STATUS_OPTIONS, "open_id": open,
        "draft": draft if draft and draft.get("order_id") == open else None,
        "csrf": csrf_token(request), "flash": pop_flash(request), "error": error,
        "today": today_eat(), "now": datetime.now(EAT),
    })


def _reopen(back: str, order_id: str) -> RedirectResponse:
    """Back to the same list, with this order's panel open."""
    sep = "&" if "?" in back else "?"
    return RedirectResponse(f"{back}{sep}open={order_id}", status_code=303)


@router.post("/orders/{order_id}", dependencies=[Depends(check_csrf)])
async def save_order(request: Request, order_id: str, user: User = Depends(require_editor)):
    """'Save changes' in an order's panel. If refused, the panel reopens with what was typed."""
    form = dict(await request.form())
    back = form.get("back") if (form.get("back") or "").startswith("/orders") else "/orders"
    try:
        svc.save_order(user, order_id, form)
        saved(request, user, f"{order_id} saved.", "orders", order_id)
        return RedirectResponse(back, status_code=303)
    except (ValueError, KeyError):
        not_saved(request, "Amount received must be a number.", "error")
    except SupabaseError as e:
        if "Someone changed" in str(e):          # show their change; don't put old typing over it
            flash(request, f"Someone changed {order_id} while you were editing. Below is the latest: make your change again.", "error")
            return _reopen(back, order_id)
        flash(request, str(e), "error")
    request.session["order_draft"] = {k: v for k, v in form.items() if k not in ("csrf", "back")} | {"order_id": order_id}
    return _reopen(back, order_id)

@router.get("/orders/export.csv")
def export(tab: str | None = None, rider: str | None = None,
           start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"),
           q: str | None = None, user: User = Depends(require_admin)):
    """'Export CSV': the current tab and filters, all pages, full phone numbers (admins only)."""
    name, content = svc.export_csv(user, svc.make_filters(tab, rider, start, end, q, None))
    return Response(content, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})