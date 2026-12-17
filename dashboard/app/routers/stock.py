from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from datetime import datetime

from ..services import stock_service as svc
from ..services.today_service import EAT, today_eat
from ..services.messages import saved,not_saved
from ..session import User, check_csrf, csrf_token, flash, pop_flash, require_admin, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


def _back() -> RedirectResponse:
    return RedirectResponse("/stock", status_code=303)


@router.get("/stock")
def stock_page(request: Request, user: User = Depends(require_user)):
    """The stock table, the three cards and recent entries."""
    error = None
    try:
        view = svc.load_stock(user)
    except SupabaseError as e:
        view, error = svc.StockView(), str(e)
    return templates.TemplateResponse(request, "stock.html", {
        "user": user, "view": view, "csrf": csrf_token(request), "flash": pop_flash(request), "error": error,"today": today_eat(), "now": datetime.now(EAT),
    })



@router.post("/stock/purchase", dependencies=[Depends(check_csrf)])
async def record_purchase(request: Request, user: User = Depends(require_admin)):
    """'Record purchase' form."""
    form = dict(await request.form())
    try:
        log_id = svc.record_purchase(user, form)
        saved(request, user, f"Purchase {log_id} saved.", "stock_log", log_id)
    except (SupabaseError, ValueError, KeyError) as e:
        not_saved(request, str(e) if isinstance(e, SupabaseError) else "Please fill in item, quantity and amount.", "error")
    return _back()


@router.post("/stock/adjust", dependencies=[Depends(check_csrf)])
def adjust(request: Request, good_id: str = Form(...), change: int = Form(...), reason: str = Form(""),
           user: User = Depends(require_admin)):
    """'Adjust stock' form: + found, - lost or damaged."""
    try:
        log_id = svc.adjust_stock(user, good_id, change, reason)
        saved(request, user, f"Adjustment {log_id} saved.", "stock_log", log_id)
    except SupabaseError as e:
        flash(request, str(e), "error")
    return _back()


@router.post("/stock/{good_id}/reorder", dependencies=[Depends(check_csrf)])
def reorder(request: Request, good_id: str, level: str = Form(""), user: User = Depends(require_admin)):
    """'Reorder at' box. Blank = no threshold."""
    try:
        value = int(level) if level.strip() else None
        if svc.set_reorder_level(user, good_id, value):
            saved(request, user, "Reorder level saved.", "goods", good_id)
        else:
            flash(request, "That item can't be changed.", "error")
    except ValueError:
        not_saved(request, "Reorder level must be a whole number.", "error")
    except SupabaseError as e:
        flash(request, str(e), "error")
    return _back()

@router.post("/stock/entries/{log_id}/undo", dependencies=[Depends(check_csrf)])
def undo(request: Request, log_id: str, reason: str = Form(""), user: User = Depends(require_admin)):
    """'Undo' on a recent entry."""
    try:
        svc.undo_entry(user, log_id, reason)
        flash(request, f"{log_id} undone.", "ok")
    except SupabaseError as e:
        flash(request, str(e), "error")
    return _back()