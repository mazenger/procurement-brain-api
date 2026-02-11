from pydantic import BaseModel, Field, model_validator
from typing import Optional, List
from enum import Enum


class RiskTolerance(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TimeHorizon(str, Enum):
    IMMEDIATE = "immediate"
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"


class ChatInput(BaseModel):
    session_id: str
    question: str
    part_number: Optional[str] = Field(None, description="Part number / MPN to evaluate")
    product_line: Optional[str] = Field(None, description="Product line or product family")
    budget_limit: Optional[float] = Field(None, description="Maximum budget in dollars")
    risk_tolerance: Optional[RiskTolerance] = Field(None, description="User risk tolerance level")
    alt_supplier_ok: Optional[bool] = Field(None, description="Whether alternative suppliers are acceptable")
    time_horizon_weeks: Optional[int] = Field(None, description="Time horizon in weeks")
    additional_notes: Optional[str] = Field(None, description="Any additional context from user")


class MissingField(BaseModel):
    field_name: str
    question: str
    required: bool = False


class AnalyzeRequest(BaseModel):
    session_id: str = Field(description="Session ID from /chat/input")


class ClarifyingQuestionsResponse(BaseModel):
    session_id: str
    has_missing_info: bool
    missing_fields: List[MissingField]
    extracted_data: dict


class DecisionRequest(BaseModel):
    session_id: str = Field(description="Session ID — part_number/product_line are read from the session (set by /chat/analyze)")
    part_number: Optional[str] = Field(None, description="Optional override: part number (com_id) to evaluate")
    product_line: Optional[str] = Field(None, description="Optional override: product line to evaluate")


class ActionableAdvice(BaseModel):
    action: str = Field(description="One of: BUY, WAIT, RE-SOURCE")
    title: str = Field(description="Short title with key figure, e.g. 'Immediate Buy ($800k)'")
    detail: str = Field(description="Specific advice with dollar amounts, quantities, timelines")


class DecisionResponse(BaseModel):
    part_number: str = Field(description="Part number / identifier this decision applies to")
    recommendation: str
    confidence: float
    rationale: Optional[str]
    actionable_advice: Optional[List[ActionableAdvice]] = None
    user_context_applied: Optional[dict] = None


class DecisionListResponse(BaseModel):
    session_id: str
    total_parts: int
    decisions: List[DecisionResponse]

class BomComponentDecision(BaseModel):
    RECOMMENDATION_ACTION: str | None
    BOM_ID: str | None
    SE_PN: str | None
    CPN: str | None
    PRODUCT_LINE: str | None
    SE_MAN: str | None
    RECOMMENDATION: str | None
    RATIONALE: str | None