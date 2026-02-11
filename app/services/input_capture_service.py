"""Input Capture Stage - Extracts known signals and identifies missing information."""
import json
import re
from typing import Optional, List, Tuple
from app.config import openai_client
from app.schemas.schemas import ChatInput, MissingField, ClarifyingQuestionsResponse

# JSON schema that the LLM must follow when extracting signals
_EXTRACTION_SCHEMA = {
    "part_number": "string or null — exact part number / model number / MPN mentioned (e.g. 'STM32F407', 'LM7805')",
    "product_line": "string or null — product line or product family mentioned (e.g. 'STM32', 'automotive sensors')",
    "budget_limit": "number or null — budget in dollars (e.g. $2M → 2000000)",
    "inventory_percent": "number or null — inventory level as percentage",
    "forecast_change": "number or null — forecast change as percentage",
    "lead_time_concern": "boolean or null — true if lead times are rising/increasing",
    "time_horizon": "string or null — one of: 'immediate', 'short_term', 'long_term'",
    "risk_tolerance_hint": "string or null — one of: 'low', 'medium', 'high'",
    "part_category": "string or null — type of component mentioned",
    "region": "string or null — geographic region mentioned",
}


def extract_signals_from_question(question: str) -> dict:
    """Use the LLM to analyze a natural language question and extract structured signals.
    
    Falls back to regex-based extraction if the LLM call fails.
    Returns a dict with extracted values (may be partial).
    """
    try:
        return _extract_signals_llm(question)
    except Exception:
        return _extract_signals_regex(question)


def _extract_signals_llm(question: str) -> dict:
    """Call the LLM to extract structured signals from the user question."""
    schema_description = json.dumps(_EXTRACTION_SCHEMA, indent=2)

    prompt = f"""You are a procurement data extraction assistant.
Analyze the following user question and extract any procurement signals you can find.

## User Question
\"{question}\"

## Output Format
Return ONLY a valid JSON object with these keys (use null for values you cannot determine):
{schema_description}

Important rules:
- Convert dollar amounts to raw numbers (e.g. "$2M" → 2000000, "$500k" → 500000).
- Convert percentages to plain numbers (e.g. "60%" → 60).
- Only include keys where you found a clear signal. Omit keys with null values.
- Return ONLY the JSON object, no markdown fences, no explanation."""

    response = openai_client.chat.completions.create(
        model="us.anthropic.claude-3-7-sonnet-20250219-v1:0",
        messages=[
            {"role": "system", "content": "You extract structured procurement data from natural language. Respond only with valid JSON."},
            {"role": "user", "content": prompt}
        ],
        temperature=0.0,
        max_tokens=300
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if the model wraps them anyway
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)

    extracted = json.loads(raw)

    # Remove any keys the LLM returned as null
    return {k: v for k, v in extracted.items() if v is not None}


def _extract_signals_regex(question: str) -> dict:
    """Fallback: regex-based signal extraction from the user question."""
    extracted = {}
    text = question.lower()
    
    # Extract budget/dollar amounts
    budget_match = re.search(r'\$?([\d,]+(?:\.\d+)?)\s*(?:m(?:illion)?|k)?(?:\s*(?:worth|budget|spend|purchase))?', text)
    if budget_match:
        amount_str = budget_match.group(1).replace(',', '')
        amount = float(amount_str)
        # Check for million/k suffix
        if 'm' in text[budget_match.end():budget_match.end()+10]:
            amount *= 1_000_000
        elif 'k' in text[budget_match.end():budget_match.end()+5]:
            amount *= 1_000
        extracted['budget_limit'] = amount
    
    # Extract inventory percentage
    inv_match = re.search(r'inventory\s*(?:is|at)?\s*(\d+(?:\.\d+)?)\s*%', text)
    if inv_match:
        extracted['inventory_percent'] = float(inv_match.group(1))
    
    # Extract forecast change
    forecast_match = re.search(r'forecast\s*(?:increased|decreased|changed)?\s*(\d+(?:\.\d+)?)\s*%', text)
    if forecast_match:
        extracted['forecast_change'] = float(forecast_match.group(1))
    
    # Extract lead time
    lead_match = re.search(r'lead\s*time[s]?\s*(?:are|is)?\s*(?:creeping\s*up|increasing|rising)', text)
    if lead_match:
        extracted['lead_time_concern'] = True
    
    # Extract time horizon keywords
    if any(word in text for word in ['immediate', 'urgent', 'now', 'asap']):
        extracted['time_horizon'] = 'immediate'
    elif any(word in text for word in ['q4', 'quarter', 'next month', 'short term']):
        extracted['time_horizon'] = 'short_term'
    elif any(word in text for word in ['long term', 'annual', 'year']):
        extracted['time_horizon'] = 'long_term'
    
    # Extract risk tolerance hints
    if any(word in text for word in ['critical', 'essential', 'cannot afford', 'line-down']):
        extracted['risk_tolerance_hint'] = 'low'
    elif any(word in text for word in ['flexible', 'can wait', 'not urgent']):
        extracted['risk_tolerance_hint'] = 'high'
    
    # Extract part category hints
    if 'microcontroller' in text:
        extracted['part_category'] = 'microcontroller'
    elif 'capacitor' in text:
        extracted['part_category'] = 'capacitor'
    elif 'resistor' in text:
        extracted['part_category'] = 'resistor'
    
    # Extract region
    if 'asia' in text:
        extracted['region'] = 'Asia'
    elif 'europe' in text:
        extracted['region'] = 'Europe'
    elif 'america' in text or 'us' in text:
        extracted['region'] = 'Americas'
    
    return extracted


def identify_missing_fields(chat_input: ChatInput, extracted: dict) -> List[MissingField]:
    """Identify which fields are missing and need clarification."""
    missing = []
    
    # Check part number / product line — at least one is needed to make a decision
    has_part = chat_input.part_number is not None or 'part_number' in extracted
    has_product_line = chat_input.product_line is not None or 'product_line' in extracted
    if not has_part and not has_product_line:
        missing.append(MissingField(
            field_name='part_number',
            question='What is the part number or product line you are asking about?',
            required=True
        ))
    
    # Check budget
    if chat_input.budget_limit is None and 'budget_limit' not in extracted:
        missing.append(MissingField(
            field_name='budget_limit',
            question='What is your maximum budget for this purchase?',
            required=False
        ))
    
    # Check risk tolerance
    if chat_input.risk_tolerance is None and 'risk_tolerance_hint' not in extracted:
        missing.append(MissingField(
            field_name='risk_tolerance',
            question='What is your risk tolerance? (Low / Medium / High)',
            required=True
        ))
    
    # Check alternative suppliers
    if chat_input.alt_supplier_ok is None:
        missing.append(MissingField(
            field_name='alt_supplier_ok',
            question='Are alternative suppliers acceptable for this part?',
            required=False
        ))
    
    # Check time horizon
    if chat_input.time_horizon_weeks is None and 'time_horizon' not in extracted:
        missing.append(MissingField(
            field_name='time_horizon_weeks',
            question='What is your time horizon? (Immediate / Short-term / Long-term)',
            required=False
        ))
    
    return missing


def process_input_capture(chat_input: ChatInput) -> ClarifyingQuestionsResponse:
    """Main entry point for input capture stage.
    
    Parses the user question, extracts known signals, and identifies missing info.
    """
    extracted = extract_signals_from_question(chat_input.question)
    
    # If product_line wasn't extracted but part_category was, use it as product_line
    if 'product_line' not in extracted and 'part_category' in extracted:
        extracted['product_line'] = extracted['part_category']
    
    # Merge explicitly provided fields into extracted
    if chat_input.part_number is not None:
        extracted['part_number'] = chat_input.part_number
    if chat_input.product_line is not None:
        extracted['product_line'] = chat_input.product_line
    if chat_input.budget_limit is not None:
        extracted['budget_limit'] = chat_input.budget_limit
    if chat_input.risk_tolerance is not None:
        extracted['risk_tolerance'] = chat_input.risk_tolerance.value
    if chat_input.alt_supplier_ok is not None:
        extracted['alt_supplier_ok'] = chat_input.alt_supplier_ok
    if chat_input.time_horizon_weeks is not None:
        extracted['time_horizon_weeks'] = chat_input.time_horizon_weeks
    if chat_input.additional_notes:
        extracted['additional_notes'] = chat_input.additional_notes
    
    missing_fields = identify_missing_fields(chat_input, extracted)
    
    return ClarifyingQuestionsResponse(
        session_id=chat_input.session_id,
        has_missing_info=len(missing_fields) > 0,
        missing_fields=missing_fields,
        extracted_data=extracted
    )
