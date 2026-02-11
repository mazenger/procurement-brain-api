from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.config import get_db
from app.services.decision_service import (
    compute_recommendation,
    get_decision_user_context,
    get_decision_actionable_advice,
)
from app.schemas.schemas import (
    DecisionRequest,
    DecisionResponse,
    DecisionListResponse,
    ActionableAdvice,
)

router = APIRouter(prefix="/decision", tags=["decision"])


def _build_decision_response(decision) -> DecisionResponse:
    """Convert a Decision ORM object to a DecisionResponse."""
    user_context = get_decision_user_context(decision)
    advice_data = get_decision_actionable_advice(decision)
    advice = [
        ActionableAdvice(
            action=a.get("action", ""),
            title=a.get("title", ""),
            detail=a.get("detail", ""),
        )
        for a in advice_data
    ] if advice_data else None

    return DecisionResponse(
        part_number=decision.part_number,
        recommendation=decision.recommendation,
        confidence=decision.confidence,
        rationale=decision.rationale,
        actionable_advice=advice,
        user_context_applied=user_context if user_context else None,
    )


@router.post("/", response_model=DecisionListResponse)
def get_decision(
    body: DecisionRequest,
    db: Session = Depends(get_db),
):
    """Compute procurement decisions.

    Reads `part_number` / `product_line` from the session (set by /chat/analyze).
    You can also pass them explicitly to override.

    - **part_number** → single-part decision (1 result)
    - **product_line** → one decision per part in that product line

    Returns a list of per-part decisions, each with actionable advice.
    """
    try:
        decisions = compute_recommendation(
            db,
            session_id=body.session_id,
            part_number=body.part_number,
            product_line=body.product_line,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return DecisionListResponse(
        session_id=body.session_id,
        total_parts=len(decisions),
        decisions=[_build_decision_response(d) for d in decisions],
    )
