"""The Undo button on the dark 'Saved' toast."""
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from ..services import messages as svc
from ..session import User, check_csrf, flash, require_admin
from ..supabase import SupabaseError

router = APIRouter()


@router.post("/undo", dependencies=[Depends(check_csrf)])
def undo(request: Request, table: str = Form(...), record_id: str = Form(...), back: str = Form(""),
         user: User = Depends(require_admin)):
    """Puts the record back as it was, then returns to the same page."""
    try:
        svc.undo_save(user, table, record_id)
        flash(request, f"Undone. {record_id} is back as it was.", "ok")
    except SupabaseError as e:
        flash(request, str(e), "error")
    return RedirectResponse(svc.safe_back(back), status_code=303)