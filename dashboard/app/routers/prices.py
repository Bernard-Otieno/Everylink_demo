"""Prices page: thin routes. Read the address bar or form -> call the service -> show or go back."""
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response

from ..services import prices_service as svc
from ..services.messages import saved, not_saved
from ..services.today_service import EAT, today_eat
from ..session import User, check_csrf, csrf_token, flash, pop_flash, require_admin, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


@router.get("/prices")
def prices_page(request: Request, sort: str = "group", item: str | None = None,
                user: User = Depends(require_user)):
    """Price list, cards, charts and 'Change a price'."""
    error = None
    try:
        view = svc.load_prices(user, sort)
    except SupabaseError as e:
        view, error = svc.PricesView(), str(e)
    return templates.TemplateResponse(request, "prices.html", {
        "user": user, "view": view, "sorts": svc.SORTS, "chosen": item, "pending": request.session.pop("price_pending", None),
        "csrf": csrf_token(request), "flash": pop_flash(request), "error": error,
        "today": today_eat(), "now": datetime.now(EAT),
    })

@router.post("/prices", dependencies=[Depends(check_csrf)])
async def change_price(request: Request, user: User = Depends(require_admin)):
    """'Save changes'. If that date already has a price, the page asks before replacing it."""
    form = dict(await request.form())
    try:
        price_id = svc.set_price(user, form)
        flash(request, f"Price saved ({price_id}). Orders already placed keep their old price.", "ok")
    except (ValueError, KeyError):
        not_saved(request, "Selling and buying prices must be numbers.", "error")
    except SupabaseError as e:
        if str(e).startswith("Already scheduled"):
            request.session["price_pending"] = {k: v for k, v in form.items() if k != "csrf"} | {"message": str(e)}
        else:
            not_saved(request, e)
    return RedirectResponse(f"/prices?item={form.get('good_id', '')}", status_code=303)


@router.get("/prices/export.csv")
def export(user: User = Depends(require_user)):
    """'Export CSV': today's price list (buying prices only for people who may see them)."""
    name, content = svc.export_csv(user)
    return Response(content, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})