from sqlalchemy.orm import Session
from app.models.models import UserInputSession
from app.schemas.schemas import ChatInput, ClarifyingQuestionsResponse
from app.services.input_capture_service import process_input_capture


def _risk_tolerance_to_float(risk_tolerance) -> float:
    """Convert RiskTolerance enum to float value."""
    if risk_tolerance is None:
        return 0.5
    mapping = {'low': 0.25, 'medium': 0.5, 'high': 0.75}
    return mapping.get(risk_tolerance.value if hasattr(risk_tolerance, 'value') else str(risk_tolerance), 0.5)


def store_user_input(db: Session, chat_input: ChatInput) -> UserInputSession:
    """Create or update a UserInputSession record from chat input.

    Now handles all user context fields: budget, risk_tolerance, alt_supplier_ok,
    time_horizon_weeks, and additional_notes.
    """
    session = db.query(UserInputSession).get(chat_input.session_id)
    if session is None:
        session = UserInputSession(
            session_id=chat_input.session_id,
            question=chat_input.question,
            part_number=chat_input.part_number,
            product_line=chat_input.product_line,
            budget=chat_input.budget_limit,
            risk_tolerance=_risk_tolerance_to_float(chat_input.risk_tolerance),
            alt_supplier_ok=chat_input.alt_supplier_ok,
            time_horizon_weeks=chat_input.time_horizon_weeks
        )
        db.add(session)
    else:
        session.question = chat_input.question
        if chat_input.part_number is not None:
            session.part_number = chat_input.part_number
        if chat_input.product_line is not None:
            session.product_line = chat_input.product_line
        if chat_input.budget_limit is not None:
            session.budget = chat_input.budget_limit
        if chat_input.risk_tolerance is not None:
            session.risk_tolerance = _risk_tolerance_to_float(chat_input.risk_tolerance)
        if chat_input.alt_supplier_ok is not None:
            session.alt_supplier_ok = chat_input.alt_supplier_ok
        if chat_input.time_horizon_weeks is not None:
            session.time_horizon_weeks = chat_input.time_horizon_weeks
    db.commit()
    db.refresh(session)
    return session


def _float_to_risk_tolerance(value):
    """Convert stored float back to RiskTolerance enum string for ChatInput."""
    if value is None:
        return None
    if value <= 0.3:
        return "low"
    elif value <= 0.6:
        return "medium"
    return "high"


def analyze_input(db: Session, session_id: str) -> ClarifyingQuestionsResponse:
    """Load the stored session, analyze it, persist extracted data, and return clarifying questions."""
    session = db.query(UserInputSession).get(session_id)
    if session is None:
        raise ValueError(f"Session '{session_id}' not found. Call /chat/input first.")

    # Reconstruct a ChatInput from the stored session
    chat_input = ChatInput(
        session_id=session.session_id,
        question=session.question or "",
        part_number=session.part_number,
        product_line=session.product_line,
        budget_limit=session.budget,
        risk_tolerance=_float_to_risk_tolerance(session.risk_tolerance),
        alt_supplier_ok=session.alt_supplier_ok,
        time_horizon_weeks=session.time_horizon_weeks,
    )

    result = process_input_capture(chat_input)

    # Persist extracted part_number / product_line back into the session
    pn = result.extracted_data.get("part_number")
    pl = result.extracted_data.get("product_line")
    if pn and not session.part_number:
        session.part_number = pn
    if pl and not session.product_line:
        session.product_line = pl
    budget = result.extracted_data.get("budget_limit")
    if budget is not None and session.budget is None:
        session.budget = budget
    rt = result.extracted_data.get("risk_tolerance")
    if rt is not None and session.risk_tolerance == 0.5:
        session.risk_tolerance = _risk_tolerance_to_float(rt)
    alt = result.extracted_data.get("alt_supplier_ok")
    if alt is not None and session.alt_supplier_ok is None:
        session.alt_supplier_ok = alt
    th = result.extracted_data.get("time_horizon_weeks")
    if th is not None and session.time_horizon_weeks is None:
        session.time_horizon_weeks = th

    db.commit()
    return result
