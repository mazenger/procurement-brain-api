from typing import Optional
from sqlalchemy.orm import Session
from app.models.models import PartSnapshot, InternalInventory, Decision, UserInputSession
from app.services import risk_engine


def compute_recommendation(db: Session, part_number: str, session_id: str) -> Decision:
    """Compute composite risk and produce a Decision record.

    This function loads available data for the part and session, computes
    a deterministic risk score and a simple recommendation, stores the
    decision record, and returns it.
    """
    part = db.query(PartSnapshot).get(part_number)
    inv = db.query(InternalInventory).get(part_number)
    user_session = db.query(UserInputSession).get(session_id)

    # Score components using risk engine
    lifecycle_score = risk_engine.score_lifecycle_status(part.lifecycle_status) if part else 0.5
    lead_score = risk_engine.score_lead_time(part.lead_time_weeks) if part else 0.5
    inventory_score = risk_engine.score_inventory_percent(inv.inventory_percent) if inv else 0.5
    forecast_score = risk_engine.score_forecast_change(inv.forecast_change_pct) if inv else 0.5

    scores = {
        "lifecycle": lifecycle_score,
        "lead_time": lead_score,
        "inventory": inventory_score,
        "forecast": forecast_score,
    }

    composite = risk_engine.composite_risk(scores)

    # Simple rule-based recommendation
    if composite >= 0.75:
        recommendation = "High risk: Source alternative supplier or delay purchase"
    elif composite >= 0.4:
        recommendation = "Moderate risk: Monitor closely and consider alternatives"
    else:
        recommendation = "Low risk: Proceed with purchase"

    confidence = max(0.0, min(1.0, 1.0 - composite))

    rationale_lines = []
    rationale_lines.append(f"composite_risk={composite:.3f}")
    rationale_lines.append(f"lifecycle_score={lifecycle_score:.2f}")
    rationale_lines.append(f"lead_time_score={lead_score:.2f}")
    rationale_lines.append(f"inventory_score={inventory_score:.2f}")
    rationale_lines.append(f"forecast_score={forecast_score:.2f}")
    if user_session and user_session.question:
        rationale_lines.append(f"user_note={user_session.question}")

    rationale = "; ".join(rationale_lines)

    decision = Decision(
        part_number=part_number,
        recommendation=recommendation,
        confidence=confidence,
        rationale=rationale,
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    return decision
