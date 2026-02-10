import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# SQLAlchemy Declarative Base shared across models
Base = declarative_base()

# Oracle connection is configured from environment variables
# Supported env vars: ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN (EZCONNECT), ORACLE_TNS (TNS name), ORACLE_ENCODING
ORACLE_USER = os.getenv("ORACLE_USER")
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD")
ORACLE_DSN = os.getenv("ORACLE_DSN")  # e.g. host:port/service_name (EZCONNECT)
ORACLE_TNS = os.getenv("ORACLE_TNS")  # e.g. TNS alias configured in tnsnames.ora
ORACLE_ENCODING = os.getenv("ORACLE_ENCODING", "UTF-8")

def _build_db_url() -> str:
    # Prefer TNS if provided, then EZCONNECT. Fall back to sqlite for local dev.
    if ORACLE_TNS and ORACLE_USER and ORACLE_PASSWORD:
        dsn = ORACLE_TNS
    elif ORACLE_DSN and ORACLE_USER and ORACLE_PASSWORD:
        dsn = ORACLE_DSN
    else:
        return "sqlite:///:memory:"
    return f"oracle+cx_oracle://{ORACLE_USER}:{ORACLE_PASSWORD}@{dsn}/?encoding={ORACLE_ENCODING}&nencoding={ORACLE_ENCODING}"

DATABASE_URL = _build_db_url()

# Create engine and session factory
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """FastAPI dependency that yields a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
