import os
from sqlalchemy import Column, Integer, BigInteger, String, Float, Boolean, Text, DateTime, Sequence
from sqlalchemy.sql import func
from app.config import Base

# When running against Oracle, tables live in schema 'A156475'.
# For local dev (SQLite), schemas are not supported — omit them.
_USE_SCHEMA = bool(os.getenv("ORACLE_DSN"))
_SCHEMA_ARGS = {'schema': 'A156475'} if _USE_SCHEMA else {}


class PartSnapshot(Base):
    __tablename__ = "se_parts"
    __table_args__ = _SCHEMA_ARGS
    # SE_parts fields
    com_id = Column(BigInteger, primary_key=True, nullable=False)
    lifecycle_status = Column(String(100))
    predicted_obsolescence_year = Column(Integer)
    lifecycle_risk = Column(String(50))
    rohs_risk = Column(String(50))
    multi_sourcing_risk = Column(String(50))
    price_trend = Column(String(50))
    leadtime_trend = Column(String(50))
    inventory_trend = Column(String(50))
    geo_risk_grade = Column(String(50))


class CUSTOMER_DATA(Base):
    __tablename__ = "customer_data"
    __table_args__ = _SCHEMA_ARGS
    # Composite Primary Key
    bom_id = Column(String(100), primary_key=True, nullable=False)
    com_id = Column(BigInteger, primary_key=True, nullable=False)
    se_pn = Column(String(100))
    se_man = Column(String(100))
    product_line = Column(String(100))
    # BOM_data fields
    real_time_on_hand = Column(Integer)
    safety_stock_threshold = Column(Integer)
    firm_build_plan = Column(Integer)
    forecast_upside = Column(Float)
    bom_criticality = Column(String(50))
    cost_of_carry = Column(Float)
    budget_utilization = Column(Float)
    internal_lead_time = Column(String(50))


class UserInputSession(Base):
    __tablename__ = 'USER_INPUT_SESSIONS'

    session_id = Column(String(128), primary_key=True, index=True)
    question = Column(Text, nullable=True)
    part_number = Column(String(128), nullable=True)
    product_line = Column(String(128), nullable=True)
    budget = Column(Float, nullable=True)
    risk_tolerance = Column(Float, nullable=True)
    alt_supplier_ok = Column(Boolean, nullable=True)
    time_horizon_weeks = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Decision(Base):
    __tablename__ = 'DECISIONS'

    decision_id = Column(Integer, Sequence('decisions_id_seq'), primary_key=True)
    session_id = Column(String(128), nullable=True, index=True)
    part_number = Column(String(128), nullable=False, index=True)
    recommendation = Column(String(255), nullable=False)
    confidence = Column(Float, nullable=False)
    rationale = Column(Text, nullable=True)
    scores_json = Column(Text, nullable=True)
    user_context_json = Column(Text, nullable=True)
    scenarios_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
