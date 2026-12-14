from pathlib import Path

from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def kes(value) -> str:
    """12755.0 -> '12,755' (KES, no decimals, as in the style guide)."""
    if value is None or value == "":
        return "—"
    return f"{float(value):,.0f}"

templates.env.filters["kes"] = kes

def short(d) -> str:
    """date(2026, 12, 7) -> '7 Dec' (works on Windows too)."""
    return f"{d.day} {d:%b}"


templates.env.filters["short"] = short