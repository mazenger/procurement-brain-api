from sqlalchemy.orm import Session
from app.models.models import UserInputSession
from app.schemas.schemas import ChatInput


def store_user_input(db: Session, chat_input: ChatInput) -> UserInputSession:
    """Create or update a UserInputSession record from chat input.

    The ChatInput model only contains `session_id` and `question` per spec.
    Additional fields in `UserInputSession` can be extended later.
    """
    session = db.query(UserInputSession).get(chat_input.session_id)
    if session is None:
        session = UserInputSession(
            session_id=chat_input.session_id,
            question=chat_input.question
        )
        db.add(session)
    else:
        session.question = chat_input.question
    db.commit()
    db.refresh(session)
    return session
