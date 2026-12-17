"""Customers page: thin routes. Read the address bar or form -> call the service -> show or go back."""
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse

from ..services import customers_service as svc
from ..services.today_service import EAT, today_eat
from ..services.messages import saved,not_saved
from ..session import User, check_csrf, csrf_token, flash, pop_flash, require_editor, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


@router.get("/customers")
def customers_page(request: Request, tab: str | None = None, q: str | None = None, page: str | None = None,
                   c: str | None = None, user: User = Depends(require_user)):
    """The customer list with tabs, search and pages; ?c=FRM-014 opens that customer's panel."""
    f = svc.make_filters(tab, q, page, c)
    error = None
    try:
        view = svc.load_customers(user, f)
    except SupabaseError as e:
        view, error = svc.CustomersView(filters=f), str(e)
    return templates.TemplateResponse(request, "customers.html", {
        "user": user, "view": view, "f": f, "csrf": csrf_token(request), "flash": pop_flash(request),
        "error": error, "today": today_eat(), "now": datetime.now(EAT),
    })


@router.post("/customers/{farmer_id}", dependencies=[Depends(check_csrf)])
async def save_customer(request: Request, farmer_id: str, user: User = Depends(require_editor)):
    """'Save' in a customer's panel. Always comes back to the same list with the panel open."""
    form = dict(await request.form())
    back = form.get("back") if (form.get("back") or "").startswith("/customers") else f"/customers?c={farmer_id}"
    try:
        svc.save_customer(user, farmer_id, form)
        saved(request, user, f"{farmer_id} saved.", "farmers", farmer_id)
    except SupabaseError as e:
        flash(request, str(e), "error")
    return RedirectResponse(back, status_code=303)