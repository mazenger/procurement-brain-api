from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.schemas.schemas import ChatInput
from app.config import get_db
from app.services.chat_service import store_user_input

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/input", status_code=status.HTTP_201_CREATED)
def post_chat_input(payload: ChatInput, db: Session = Depends(get_db)):
    """Store the incoming chat input as a UserInputSession."""
    session = store_user_input(db, payload)
    return {"session_id": session.session_id, "status": "stored"}
