from pydantic import BaseModel
from typing import Optional


class ChatInput(BaseModel):
    session_id: str
    question: str


class DecisionResponse(BaseModel):
    recommendation: str
    confidence: float
    rationale: Optional[str]
