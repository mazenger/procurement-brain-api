from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.schemas.schemas import ChatInput, AnalyzeRequest, ClarifyingQuestionsResponse
from app.config import get_db
from app.services.chat_service import store_user_input, analyze_input

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/input", status_code=status.HTTP_201_CREATED)
def post_chat_input(payload: ChatInput, db: Session = Depends(get_db)):
    """Store the incoming chat input as a UserInputSession.
    
    Accepts natural language question along with optional user context:
    - part_number: Part number / MPN to evaluate
    - product_line: Product line or product family
    - budget_limit: Maximum budget in dollars
    - risk_tolerance: low/medium/high
    - alt_supplier_ok: Whether alternative suppliers are acceptable
    - time_horizon_weeks: Time horizon for the decision
    - additional_notes: Any extra context
    """
    session = store_user_input(db, payload)
    return {
        "session_id": session.session_id,
        "status": "stored",
        "part_number": payload.part_number,
        "product_line": payload.product_line,
        "budget": session.budget,
        "risk_tolerance": session.risk_tolerance,
        "alt_supplier_ok": session.alt_supplier_ok,
        "time_horizon_weeks": session.time_horizon_weeks
    }


@router.post("/analyze", response_model=ClarifyingQuestionsResponse)
def analyze_chat_input(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    """Analyze a previously stored session and return clarifying questions if needed.

    Requires a session_id from a prior /chat/input call. The system will:
    1. Load the stored question and context from the session
    2. Extract signals (part_number, product_line, budget, inventory %, etc.)
    3. Identify missing information
    4. Persist extracted data back into the session
    5. Return clarifying questions for the user to answer
    """
    try:
        return analyze_input(db, payload.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
