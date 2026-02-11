from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import engine, Base
from app.api import chat, decision, bom_parts

app = FastAPI(title="Procurement Brain")

# Basic CORS - adjust origins in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
app.include_router(bom_parts.router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
