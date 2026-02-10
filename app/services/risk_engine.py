from typing import Optional


def score_lifecycle_status(status: Optional[str]) -> float:
    """Return a risk score between 0 (low) and 1 (high) based on lifecycle status."""
    if not status:
        return 0.5
    s = status.strip().lower()
    if s in ("active", "production"):
        return 0.1
    if s in ("at risk", "watch"):
        return 0.4
    if s in ("end-of-life", "eol", "obsolete"):
        return 0.95
    return 0.5


def score_lead_time(lead_weeks: Optional[int]) -> float:
    """Higher lead time drives higher risk."""
    if lead_weeks is None:
        return 0.5
    if lead_weeks <= 4:
        return 0.1
    if lead_weeks <= 12:
        return 0.4
    return 0.9


def score_inventory_percent(inv_pct: Optional[float]) -> float:
    """Lower inventory percent (relative to needed stock) increases risk."""
    if inv_pct is None:
        return 0.5
    # assume inventory_percent is 0-100
    try:
        pct = float(inv_pct)
    except Exception:
        return 0.5
    if pct >= 50:
        return 0.1
    if pct >= 20:
        return 0.4
    return 0.9


def score_forecast_change(forecast_pct: Optional[float]) -> float:
    """Large negative forecast changes increase risk, positive changes reduce it."""
    if forecast_pct is None:
        return 0.5
    try:
        pct = float(forecast_pct)
    except Exception:
        return 0.5
    # forecast_pct is percentage change, e.g., -30.0 or 15.0
    if pct <= -30:
        return 0.95
    if pct <= -10:
        return 0.6
    if pct < 10:
        return 0.3
    return 0.1


def composite_risk(scores: dict, weights: Optional[dict] = None) -> float:
    """Combine multiple component scores into a composite risk (0..1).

    `scores` is a mapping of component->score where each score is 0..1.
    `weights` optionally adjusts importance; defaults are chosen sensibly.
    """
    default_weights = {
        "lifecycle": 0.40,
        "lead_time": 0.20,
        "inventory": 0.20,
        "forecast": 0.20,
    }
    if weights:
        ws = {**default_weights, **weights}
    else:
        ws = default_weights
    total_w = sum(ws.values())
    if total_w <= 0:
        return 0.5
    # normalized weighted average
    num = 0.0
    for k, w in ws.items():
        num += scores.get(k, 0.5) * w
    return max(0.0, min(1.0, num / total_w))
