from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from ..services import stats_service as svc
from ..services.today_service import EAT, today_eat
from ..session import User, csrf_token, require_user
from ..supabase import SupabaseError
from ..templating import templates

router = APIRouter()


@router.get("/statistics")
def stats_page(request: Request, period: str = "week", date: str | None = None,
               start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"),
               user: User = Depends(require_user)):
    """Statistics for a day, week, month, year, all time or a custom from-to range."""
    error = None
    try:
        stats = svc.load_stats(user, period, date, start, end)
    except SupabaseError as e:
        stats, error = svc.StatsView(key="all", start=today_eat(), end=today_eat(), anchor=today_eat()), str(e)
    return templates.TemplateResponse(request, "statistics.html", {
        "user": user, "stats": stats, "periods": svc.PERIODS, "csrf": csrf_token(request),
        "error": error, "today": today_eat(), "now": datetime.now(EAT),
    })

@router.get("/statistics/export.csv")
def export(period: str = "week", date: str | None = None,
           start: str | None = Query(None, alias="from"), end: str | None = Query(None, alias="to"),
           user: User = Depends(require_user)):
    """'Export CSV': the period's numbers and the item table."""
    name, content = svc.export_csv(user, period, date, start, end)
    return Response(content, media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})