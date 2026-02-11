import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import engine, Base
# Import models so they register with Base.metadata before create_all()
import app.models.models  # noqa: F401
from app.api import chat, decision

app = FastAPI(title="Procurement Brain")

# CORS — read allowed origins from env var (comma-separated).
# Default to localhost dev server. Use "*" only when env is not set.
_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173")
_allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    # Ensure tables exist. In production, use migrations (alembic).
    Base.metadata.create_all(bind=engine)


app.include_router(chat.router)
app.include_router(decision.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
