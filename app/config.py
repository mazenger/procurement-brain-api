import os
import openai
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool
from dotenv import load_dotenv
env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(env_path)

# cx_Oracle is only needed when connecting to Oracle DB (production).
# For local dev (SQLite fallback) it is not required.
try:
    import cx_Oracle
except ImportError:
    cx_Oracle = None

# OpenAI client configuration
openai_client = openai.OpenAI(
    api_key=os.getenv("llm_api_key", "sk-placeholder"),
    base_url=os.getenv("llm_base_url", "https://api.openai.com/v1")
)

# SQLAlchemy Declarative Base shared across models
Base = declarative_base()

# Oracle connection is configured from environment variables
# Supported env vars: ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN (EZCONNECT), ORACLE_ENCODING
ORACLE_USER = os.getenv("ORACLE_USER")
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD")
ORACLE_DSN = os.getenv("ORACLE_DSN")  # e.g. host:port/service_name (EZCONNECT)
ORACLE_ENCODING = os.getenv("ORACLE_ENCODING", "UTF-8")

def _build_db_url() -> str:
    # Use EZCONNECT if provided. Fall back to sqlite for local dev.
    if ORACLE_DSN and ORACLE_USER and ORACLE_PASSWORD:
        if cx_Oracle is None:
            raise ImportError("cx_Oracle is required for Oracle DB connections. Install with: pip install cx_Oracle")
        # Parse host:port/service_name and build a proper DSN with service_name
        host_port, service_name = ORACLE_DSN.rsplit("/", 1)
        host, port = host_port.split(":")
        dsn = cx_Oracle.makedsn(host, int(port), service_name=service_name)
        return f"oracle+cx_oracle://{ORACLE_USER}:{ORACLE_PASSWORD}@{dsn}/?encoding={ORACLE_ENCODING}&nencoding={ORACLE_ENCODING}"
    else:
        return "sqlite:///:memory:"

DATABASE_URL = _build_db_url()

# Create engine and session factory.
# For in-memory SQLite, use StaticPool so all connections share the same DB.
_is_sqlite_memory = DATABASE_URL == "sqlite:///:memory:"
if _is_sqlite_memory:
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """FastAPI dependency that yields a SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
