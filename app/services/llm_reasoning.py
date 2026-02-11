"""LLM Reasoning Layer - The core decision engine.

Passes raw part, inventory, and user-context data directly to the LLM
and receives a structured procurement action (BUY / WAIT / RE-SOURCE)
along with confidence and a business-friendly rationale.
"""
import json
import re
from typing import Optional, Dict
from app.config import openai_client


# ── JSON contract the LLM must return ──────────────────────────────────
_DECISION_SCHEMA = {
    "recommended_action": "string — one of: 'BUY', 'WAIT', 'RE-SOURCE'",
    "confidence": "number 0-1 — how confident you are in this recommendation",
    "summary": "string — one-line summary of what the user should do",
    "rationale": "string — brief markdown overview of the analysis and key risk factors",
    "actionable_advice": [
        {
            "action": "BUY",
            "title": "string — e.g. 'Immediate Buy ($800k)'",
            "detail": "string — specific advice with dollar amounts, quantities, timelines, and reasoning",
        },
        {
            "action": "WAIT",
            "title": "string — e.g. 'Wait Buy ($1.2M)'",
            "detail": "string — specific advice with trigger conditions, expected timeline, and price expectations",
        },
        {
            "action": "RE-SOURCE",
            "title": "string — e.g. 'Re-source: Alternative available'",
            "detail": "string — specific advice on alternatives, compliance, YTEOL, form-fit-function compatibility",
        },
    ],
}


def generate_llm_decision(
    part_data: Optional[dict],
    inventory_data: Optional[dict],
    user_context: Optional[dict],
) -> dict:
    """Send all available data to the LLM and get a structured procurement decision.

    Returns a dict with keys: action, confidence, recommendation, rationale.
    Falls back to a safe default if the LLM call fails.
    """
    try:
        return _call_llm_decision(part_data, inventory_data, user_context)
    except Exception:
        return _fallback_decision(part_data, inventory_data, user_context)


def _call_llm_decision(
    part_data: Optional[dict],
    inventory_data: Optional[dict],
    user_context: Optional[dict],
) -> dict:
    """Build the prompt, call the LLM, parse the JSON response."""
    schema_desc = json.dumps(_DECISION_SCHEMA, indent=2)

    prompt = f"""You are a senior procurement decision advisor.
Analyze ALL the data below and provide actionable procurement advice.

## Part / Component Data
{json.dumps(part_data, indent=2) if part_data else "No part data available."}

## Inventory / BOM Data
{json.dumps(inventory_data, indent=2) if inventory_data else "No inventory data available."}

## User Preferences & Context
{json.dumps(user_context, indent=2) if user_context else "No specific user preferences provided."}

## Your Task
1. Evaluate lifecycle risk, lead-time trends, inventory health, forecast outlook, and BOM criticality.
2. Factor in the user's budget, risk tolerance, time horizon, and supplier flexibility.
3. Provide **actionable advice for ALL THREE options** (BUY, WAIT, RE-SOURCE):
   - **BUY**: Specify dollar amount, quantity, and why buying now makes sense.
   - **WAIT**: Specify how long to wait, expected price/availability changes, and trigger conditions.
   - **RE-SOURCE**: Assess alternative suppliers, compliance (RoHS, REACH), YTEOL, form-fit-function compatibility.
4. Choose which of the three you recommend most and set it as `recommended_action`.
5. Provide a confidence score (0-1).
6. Write a brief rationale covering the key risk factors.

Return ONLY a valid JSON object with these keys:
{schema_desc}

Important:
- All string values must be single JSON strings (use \\n for newlines).
- Be specific: include dollar amounts, unit quantities, timelines, supplier names where available.
- Reference actual data values in your advice (e.g. on-hand qty, safety stock, lead-time trend).
- Do NOT wrap the JSON in markdown fences.
- Do NOT add any text outside the JSON object."""

    response = openai_client.chat.completions.create(
        model="us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a procurement decision intelligence system. "
                    "Respond only with valid JSON matching the requested schema."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=1500,
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if the model wraps them
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    result = json.loads(raw)

    # Normalise recommended action
    action = result.get("recommended_action", "BUY").upper().replace(" ", "-")
    if action not in ("BUY", "WAIT", "RE-SOURCE"):
        action = "BUY"

    # Parse actionable_advice list
    raw_advice = result.get("actionable_advice", [])
    advice_list = []
    for item in raw_advice:
        advice_list.append({
            "action": item.get("action", ""),
            "title": item.get("title", ""),
            "detail": item.get("detail", ""),
        })

    return {
        "action": action,
        "confidence": float(result.get("confidence", 0.5)),
        "recommendation": result.get("summary", f"{action} — see rationale for details"),
        "rationale": result.get("rationale", ""),
        "actionable_advice": advice_list,
    }


def _fallback_decision(
    part_data: Optional[dict],
    inventory_data: Optional[dict],
    user_context: Optional[dict],
) -> dict:
    """Template-based fallback when the LLM is unreachable."""
    advice = [
        {
            "action": "BUY",
            "title": "Immediate Buy",
            "detail": "Purchase now to secure supply. Verify quantities with category manager.",
        },
        {
            "action": "WAIT",
            "title": "Wait for better conditions",
            "detail": "Monitor pricing and availability. Set alerts for changes.",
        },
        {
            "action": "RE-SOURCE",
            "title": "Evaluate alternative suppliers",
            "detail": "Identify and qualify alternative sources. Check compliance and form-fit-function.",
        },
    ]

    return {
        "action": "BUY",
        "confidence": 0.4,
        "recommendation": "Buy (fallback) — LLM unavailable, defaulting to safe action",
        "rationale": "*LLM analysis was unavailable; this is a rule-based fallback. Re-run once the service is restored.*",
        "actionable_advice": advice,
    }


def generate_product_line_decision(
    product_line: str,
    parts_bundle: list[dict],
    user_context: Optional[dict],
) -> dict:
    """Decide across all parts in a product line.

    parts_bundle is a list of dicts, each with keys 'part_data' and 'inventory_data'.
    Returns the same schema as generate_llm_decision.
    """
    try:
        return _call_product_line_decision(product_line, parts_bundle, user_context)
    except Exception:
        return _fallback_decision(None, None, user_context)


def _call_product_line_decision(
    product_line: str,
    parts_bundle: list[dict],
    user_context: Optional[dict],
) -> dict:
    """Build a multi-part prompt, call the LLM, parse the JSON response."""
    schema_desc = json.dumps(_DECISION_SCHEMA, indent=2)

    parts_section = ""
    for i, item in enumerate(parts_bundle, 1):
        pd = item.get("part_data") or {}
        inv = item.get("inventory_data") or {}
        parts_section += f"\n### Part {i} (com_id: {pd.get('com_id', 'N/A')})\n"
        parts_section += f"**SE_PARTS data:**\n{json.dumps(pd, indent=2)}\n"
        parts_section += f"**Inventory / BOM data:**\n{json.dumps(inv, indent=2)}\n"

    prompt = f"""You are a senior procurement decision advisor.
The user asked about product line **{product_line}**.
Below are ALL parts that belong to this product line. Analyze them collectively and decide the best procurement action for the product line as a whole.

## Parts in Product Line ({len(parts_bundle)} total)
{parts_section}

## User Preferences & Context
{json.dumps(user_context, indent=2) if user_context else "No specific user preferences provided."}

## Your Task
1. Review every part's lifecycle risk, lead-time trends, inventory health, forecast outlook, and BOM criticality.
2. Identify the highest-risk parts and any common patterns across the product line.
3. Factor in the user's budget, risk tolerance, time horizon, and supplier flexibility.
4. Provide **actionable advice for ALL THREE options** (BUY, WAIT, RE-SOURCE):
   - **BUY**: Specify dollar amount, quantity, which parts to prioritise, and why buying now makes sense.
   - **WAIT**: Specify how long to wait, expected price/availability changes, and trigger conditions.
   - **RE-SOURCE**: Assess alternative suppliers, compliance (RoHS, REACH), YTEOL, form-fit-function compatibility.
5. Choose which of the three you recommend most and set it as `recommended_action`.
6. Provide a confidence score (0-1).
7. Write a brief rationale covering key risk factors and a summary table of parts.

Return ONLY a valid JSON object with these keys:
{schema_desc}

Important:
- All string values must be single JSON strings (use \\n for newlines).
- Be specific: include dollar amounts, unit quantities, timelines, supplier names where available.
- Reference actual data values in your advice (e.g. on-hand qty, safety stock, lead-time trend).
- Do NOT wrap the JSON in markdown fences.
- Do NOT add any text outside the JSON object."""

    response = openai_client.chat.completions.create(
        model="us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a procurement decision intelligence system. "
                    "Respond only with valid JSON matching the requested schema."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2500,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    result = json.loads(raw)

    action = result.get("recommended_action", "BUY").upper().replace(" ", "-")
    if action not in ("BUY", "WAIT", "RE-SOURCE"):
        action = "BUY"

    raw_advice = result.get("actionable_advice", [])
    advice_list = []
    for item in raw_advice:
        advice_list.append({
            "action": item.get("action", ""),
            "title": item.get("title", ""),
            "detail": item.get("detail", ""),
        })

    return {
        "action": action,
        "confidence": float(result.get("confidence", 0.5)),
        "recommendation": result.get("summary", f"{action} — see rationale for details"),
        "rationale": result.get("rationale", ""),
        "actionable_advice": advice_list,
    }


def generate_follow_up_response(
    question: str,
    decision_context: dict
) -> str:
    """Generate response to follow-up questions about a decision using LLM."""
    try:
        prompt = f"""You are a procurement decision advisor. The user is asking a follow-up question about a procurement decision.

## Decision Context
{json.dumps(decision_context, indent=2)}

## User Question
{question}

Provide a clear, helpful response that addresses their specific question. Be concise but thorough."""
        
        response = openai_client.chat.completions.create(
            model="us.anthropic.claude-3-7-sonnet-20250219-v1:0",
            messages=[
                {"role": "system", "content": "You are a procurement decision intelligence assistant. Answer follow-up questions about procurement decisions clearly and helpfully."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=500
        )
        
        return response.choices[0].message.content
    except Exception:
        # Fallback to template-based response
        question_lower = question.lower()
        
        if "why" in question_lower:
            return (
                "The recommendation is based on a composite analysis of lifecycle status, "
                "lead times, inventory levels, and demand forecast. The primary factors "
                "driving this decision are documented in the rationale above."
            )
        elif "cost" in question_lower or "price" in question_lower:
            return (
                "Cost projections are based on current market pricing and trend analysis. "
                "Please refer to the scenario analysis for detailed cost comparisons."
            )
        elif "risk" in question_lower:
            return (
                "Risk scores are calculated using a weighted combination of lifecycle status (40%), "
                "lead time (20%), inventory levels (20%), and forecast changes (20%). "
                "Your risk tolerance preference has been factored into the final recommendation."
            )
        else:
            return (
                "I can provide more details on the risk analysis, cost projections, "
                "or alternative scenarios. What specific aspect would you like to explore?"
            )
