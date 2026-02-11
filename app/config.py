import os
import cx_Oracle
import openai
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from dotenv import load_dotenv 
env_path = os.path.join(os.path.dirname(__file__), ".env")
load_dotenv(env_path)


# OpenAI client configuration
openai_client = openai.OpenAI(
    api_key=os.getenv("llm_api_key"),
    base_url=os.getenv("llm_base_url")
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
        # Parse host:port/service_name and build a proper DSN with service_name
        host_port, service_name = ORACLE_DSN.rsplit("/", 1)
        host, port = host_port.split(":")
        dsn = cx_Oracle.makedsn(host, int(port), service_name=service_name)
        return f"oracle+cx_oracle://{ORACLE_USER}:{ORACLE_PASSWORD}@{dsn}/?encoding={ORACLE_ENCODING}&nencoding={ORACLE_ENCODING}"
    else:
        return "sqlite:///:memory:"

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
