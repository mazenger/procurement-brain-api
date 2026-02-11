import json
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.models import PartSnapshot, CUSTOMER_DATA, Decision, UserInputSession
from app.services.llm_reasoning import generate_llm_decision, generate_product_line_decision


def _build_user_context(user_session: Optional[UserInputSession]) -> dict:
    """Build user context dict from session."""
    if not user_session:
        return {}
    context = {}
    if user_session.budget is not None:
        context['budget_limit'] = user_session.budget
    if user_session.risk_tolerance is not None:
        # Convert float back to label
        if user_session.risk_tolerance <= 0.3:
            context['risk_tolerance'] = 'low'
        elif user_session.risk_tolerance >= 0.7:
            context['risk_tolerance'] = 'high'
        else:
            context['risk_tolerance'] = 'medium'
    if user_session.alt_supplier_ok is not None:
        context['alt_supplier_ok'] = user_session.alt_supplier_ok
    if user_session.time_horizon_weeks is not None:
        context['time_horizon_weeks'] = user_session.time_horizon_weeks
    return context


def _build_part_data(part: Optional[PartSnapshot]) -> dict:
    """Build part data dict from PartSnapshot."""
    if not part:
        return {}
    return {
        'com_id': part.com_id,
        'lifecycle_status': part.lifecycle_status,
        'predicted_obsolescence_year': part.predicted_obsolescence_year,
        'lifecycle_risk': part.lifecycle_risk,
        'rohs_risk': part.rohs_risk,
        'multi_sourcing_risk': part.multi_sourcing_risk,
        'price_trend': part.price_trend,
        'leadtime_trend': part.leadtime_trend,
        'inventory_trend': part.inventory_trend,
        'geo_risk_grade': part.geo_risk_grade,
    }


def _build_inventory_data(inv: Optional[CUSTOMER_DATA]) -> dict:
    """Build inventory data dict from CUSTOMER_DATA."""
    if not inv:
        return {}
    return {
        'bom_id': inv.bom_id,
        'com_id': inv.com_id,
        'se_pn': inv.se_pn,
        'se_man': inv.se_man,
        'product_line': inv.product_line,
        'real_time_on_hand': inv.real_time_on_hand,
        'safety_stock_threshold': inv.safety_stock_threshold,
        'firm_build_plan': inv.firm_build_plan,
        'forecast_upside': inv.forecast_upside,
        'bom_criticality': inv.bom_criticality,
        'cost_of_carry': inv.cost_of_carry,
        'budget_utilization': inv.budget_utilization,
        'internal_lead_time': inv.internal_lead_time,
    }


def _build_parts_bundle(
    db: Session, inventory_rows: List[CUSTOMER_DATA]
) -> list[dict]:
    """For each CUSTOMER_DATA row, look up its SE_PARTS record and return a bundle."""
    bundle = []
    for inv in inventory_rows:
        part = db.query(PartSnapshot).get(inv.com_id)
        bundle.append({
            "part_data": _build_part_data(part),
            "inventory_data": _build_inventory_data(inv),
        })
    return bundle


def _persist_decision(
    db: Session,
    session_id: str,
    part_label: str,
    llm_result: dict,
    user_context: dict,
) -> Decision:
    """Create and flush a single Decision row (caller commits)."""
    decision = Decision(
        session_id=session_id,
        part_number=part_label,
        recommendation=llm_result["recommendation"],
        confidence=llm_result["confidence"],
        rationale=llm_result["rationale"],
        scores_json=json.dumps({"action": llm_result["action"]}),
        user_context_json=json.dumps(user_context),
        scenarios_json=json.dumps(llm_result.get("actionable_advice", [])),
    )
    db.add(decision)
    return decision


def compute_recommendation(
    db: Session,
    session_id: str,
    part_number: Optional[str] = None,
    product_line: Optional[str] = None,
) -> List[Decision]:
    """Produce Decision records by sending data to the LLM.

    Returns a list of Decision objects — one per part analysed.

    This function:
    1. Loads the UserInputSession — reads part_number / product_line from the
       session if not explicitly provided (set by /chat/analyze)
    2. If part_number resolves → single-part LLM decision (list of 1)
    3. If part_number is missing but product_line is provided →
       loop through every part in that product line, call the LLM for each,
       and insert one Decision row per part
    4. Stores each decision with full audit trail
    """
    user_session = db.query(UserInputSession).get(session_id)
    user_context = _build_user_context(user_session)

    # Fall back to session-stored values when caller didn't provide explicit ones
    if not part_number and user_session and user_session.part_number:
        part_number = user_session.part_number
    if not product_line and user_session and user_session.product_line:
        product_line = user_session.product_line
    
    inv = db.query(CUSTOMER_DATA).filter(CUSTOMER_DATA.se_pn == part_number).first() if part_number else None
   
    decisions: List[Decision] = []

    if inv:
        # ── Single-part path ──────────────────────────────────────────
        part = db.query(PartSnapshot).get(inv.com_id)

        llm_result = generate_llm_decision(
            part_data=_build_part_data(part) or None,
            inventory_data=_build_inventory_data(inv) or None,
            user_context=user_context or None,
        )
        decisions.append(
            _persist_decision(db, session_id, str(part_number), llm_result, user_context)
        )

    elif product_line:
        # ── Product-line path — one decision per part ─────────────────
        inv_rows = db.query(CUSTOMER_DATA).filter(
            CUSTOMER_DATA.product_line.ilike(f"%{product_line}%")
        ).all()

        if not inv_rows:
            llm_result = generate_llm_decision(
                part_data=None,
                inventory_data=None,
                user_context=user_context or None,
            )
            decisions.append(
                _persist_decision(db, session_id, product_line, llm_result, user_context)
            )
        else:
            for inv in inv_rows:
                part_snapshot = db.query(PartSnapshot).get(inv.com_id)
                llm_result = generate_llm_decision(
                    part_data=_build_part_data(part_snapshot) or None,
                    inventory_data=_build_inventory_data(inv) or None,
                    user_context=user_context or None,
                )
                label = inv.se_pn or str(inv.com_id)
                decisions.append(
                    _persist_decision(db, session_id, label, llm_result, user_context)
                )

    else:
        # ── Neither part nor product line resolved ────────────────────
        llm_result = generate_llm_decision(
            part_data=None,
            inventory_data=None,
            user_context=user_context or None,
        )
        decisions.append(
            _persist_decision(db, session_id, part_number or "unknown", llm_result, user_context)
        )

    db.commit()
    for d in decisions:
        db.refresh(d)
    return decisions


def get_decision_user_context(decision: Decision) -> dict:
    """Parse user context from decision record."""
    if not decision.user_context_json:
        return {}
    return json.loads(decision.user_context_json)


def get_decision_actionable_advice(decision: Decision) -> list:
    """Parse actionable advice from decision record."""
    if not decision.scenarios_json:
        return []
    return json.loads(decision.scenarios_json)
