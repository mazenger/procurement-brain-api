from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.config import get_db
from app.services.decision_service import compute_recommendation
from app.schemas.schemas import DecisionResponse

router = APIRouter(prefix="/decision", tags=["decision"])


@router.get("/{part_number}/{session_id}", response_model=DecisionResponse)
def get_decision(part_number: str, session_id: str, db: Session = Depends(get_db)):
    """Compute a decision for `part_number` within the context of `session_id`."""
    try:
        decision = compute_recommendation(db, part_number, session_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return DecisionResponse(
        recommendation=decision.recommendation,
        confidence=decision.confidence,
        rationale=decision.rationale,
    )
