from sqlalchemy import Column, Integer, String, Float, Boolean, Text, DateTime
from sqlalchemy.sql import func
from app.config import Base


class PartSnapshot(Base):
    __tablename__ = 'PARTS_SNAPSHOT'

    part_number = Column(String(128), primary_key=True, index=True)
    lifecycle_status = Column(String(50), nullable=True)
    lead_time_weeks = Column(Integer, nullable=True)
    region = Column(String(50), nullable=True)


class InternalInventory(Base):
    __tablename__ = 'INTERNAL_INVENTORY'

    part_number = Column(String(128), primary_key=True, index=True)
    inventory_percent = Column(Float, nullable=True)
    forecast_change_pct = Column(Float, nullable=True)


class UserInputSession(Base):
    __tablename__ = 'USER_INPUT_SESSIONS'

    session_id = Column(String(128), primary_key=True, index=True)
    question = Column(Text, nullable=True)
    budget = Column(Float, nullable=True)
    risk_tolerance = Column(Float, nullable=True)
    alt_supplier_ok = Column(Boolean, nullable=True)
    time_horizon_weeks = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class Decision(Base):
    __tablename__ = 'DECISIONS'

    decision_id = Column(Integer, primary_key=True, autoincrement=True)
    part_number = Column(String(128), nullable=False, index=True)
    recommendation = Column(String(255), nullable=False)
    confidence = Column(Float, nullable=False)
    rationale = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
