"""Riders page: thin routes. Read the period or form -> call the service -> show or go back."""
from datetime import datetime

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import RedirectResponse

from ..services import riders_service as svc
from ..services.messages import saved, not_saved
from ..services.stats_service import PERIODS
from ..services.today_service import EAT, today_eat
from ..session import User, check_csrf, csrf_token, flash, pop_flash, require_admin, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


@router.get("/riders")
def riders_page(request: Request, period: str = "week", date: str | None = None,
                start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"),
                user: User = Depends(require_user)):
    """One card per rider + the orders grid, for a day, week, month, year, all time or a custom range."""
    error = None
    try:
        view = svc.load_riders(user, period, date, start, end)
    except SupabaseError as e:
        view, error = svc.RidersView(key="week", start=today_eat(), end=today_eat(), anchor=today_eat()), str(e)
    return templates.TemplateResponse(request, "riders.html", {
        "user": user, "view": view, "periods": PERIODS, "csrf": csrf_token(request),
        "here": request.url.path + (f"?{request.url.query}" if request.url.query else ""),
        "flash": pop_flash(request), "error": error, "today": today_eat(), "now": datetime.now(EAT),
    })


def _back(back: str) -> RedirectResponse:
    """Back to the same period the admin was looking at (only ever to this page)."""
    return RedirectResponse(back if back.startswith("/riders") else "/riders", status_code=303)

@router.post("/riders", dependencies=[Depends(check_csrf)])
def add_rider(request: Request, name: str = Form(""), phone: str = Form(""), back: str = Form(""),
              user: User = Depends(require_admin)):
    """'Add New Rider'."""
    try:
        rider_id = svc.save_rider(user, None, name, phone)
        saved(request, user, f"{' '.join(name.split())} added ({rider_id}).", "riders", rider_id)
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)


@router.post("/riders/{rider_id}", dependencies=[Depends(check_csrf)])
def edit_rider(request: Request, rider_id: str, name: str = Form(""), phone: str = Form(""), back: str = Form(""),
               user: User = Depends(require_admin)):
    """'Edit' on a rider card."""
    try:
        svc.save_rider(user, rider_id, name, phone)
        saved(request, user, "Rider details saved.", "riders", rider_id)
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)


@router.post("/riders/{rider_id}/retire", dependencies=[Depends(check_csrf)])
def retire(request: Request, rider_id: str, reason: str = Form(""), restore: str = Form(""), back: str = Form(""),
           user: User = Depends(require_admin)):
    """'Retire' or 'Bring back' on a rider card."""
    try:
        svc.retire_rider(user, rider_id, reason, restore == "yes")
        saved(request, user, "Rider brought back." if restore == "yes" else "Rider retired. Their orders stay as they are.",
              "riders", rider_id)
    except SupabaseError as e:
        flash(request, str(e), "error")
    return _back(back)




# ---------------------------------------------------------------- routes card (admins)
@router.post("/riders/routes/new", dependencies=[Depends(check_csrf)])
def add_route(request: Request, name: str = Form(""), rider_id: str = Form(""), from_date: str = Form(""),
              back: str = Form(""), user: User = Depends(require_admin)):
    """'Add route'."""
    try:
        route_id = svc.add_route(user, name, rider_id, from_date)
        saved(request, user, f"Route added ({route_id}). Now add its milk points.", "routes", route_id)
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)


@router.post("/riders/routes/{route_id}/rider", dependencies=[Depends(check_csrf)])
def route_rider(request: Request, route_id: str, rider_id: str = Form(""), from_date: str = Form(""),
                back: str = Form(""), user: User = Depends(require_admin)):
    """'Change rider': a rider covers the route from a date."""
    try:
        svc.set_route_rider(user, route_id, rider_id, from_date)
        flash(request, "Route rider saved. Earlier days keep the rider they had.", "ok")
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)


@router.post("/riders/routes/{route_id}/points", dependencies=[Depends(check_csrf)])
def add_point(request: Request, route_id: str, name: str = Form(""), back: str = Form(""),
              user: User = Depends(require_admin)):
    """'Add milk point'."""
    try:
        svc.add_milk_point(user, route_id, name)
        flash(request, "Milk point added.", "ok")
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)


@router.post("/riders/remove/{table}/{record_id}", dependencies=[Depends(check_csrf)])
def remove(request: Request, table: str, record_id: str, reason: str = Form(""), back: str = Form(""),
           user: User = Depends(require_admin)):
    """Remove a route, milk point or rider change (hidden, not deleted)."""
    try:
        svc.hide(user, table, record_id, reason)
        saved(request, user, "Removed.", table, record_id)
    except (ValueError, SupabaseError) as e:
        flash(request, str(e), "error")
    return _back(back)