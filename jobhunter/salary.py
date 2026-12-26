"""Convert listed pay to a yearly range."""
from __future__ import annotations

PER_YEAR = {"yearly": 1, "monthly": 12, "weekly": 52, "daily": 260, "hourly": 2080}


def annual_range(low: float | None, high: float | None, interval: str | None) -> tuple[float, float] | None:
    """(low, high) per year, or None if pay isn't listed or its interval is unknown."""
    rate = PER_YEAR.get((interval or "").lower())
    if rate and rate > 1 and low and high and high >= low * rate:
        # Sites sometimes pair a monthly (or hourly) low with the yearly high from the same ad.
        return low * rate, high
    amounts = [a * rate for a in (low, high) if a] if rate else []
    return (min(amounts), max(amounts)) if amounts else None


def salary_text(low: float | None, high: float | None, interval: str | None,
                currency: str | None = None, source: str | None = None) -> str:
    """'$70,000–$85,000', '$27,040', '$60,000–$80,000 (est.)', or '' if not listed."""
    yearly = annual_range(low, high, interval)
    if not yearly:
        return ""
    sign = "$" if (currency or "USD").upper() == "USD" else f"{currency} "
    lo, hi = (f"{sign}{round(a):,}" for a in yearly)
    return (lo if lo == hi else f"{lo}–{hi}") + (" (est.)" if source == "estimated" else "")
