from sqlalchemy import String, Float, Date, DateTime, Boolean, Integer, JSON, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column
from ..database import Base

class Bond(Base):
    __tablename__ = "bonds"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    issuer: Mapped[str] = mapped_column(String(200), index=True)
    sector: Mapped[str] = mapped_column(String(100), default="Other")
    face_value: Mapped[float] = mapped_column(Float)
    coupon_rate: Mapped[float] = mapped_column(Float)
    issue_date: Mapped[str] = mapped_column(String(10))
    maturity_date: Mapped[str] = mapped_column(String(10), index=True)
    frequency: Mapped[int] = mapped_column(Integer, default=2)
    rating: Mapped[str] = mapped_column(String(8), index=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    seniority: Mapped[str] = mapped_column(String(30), default="Senior Unsecured")
    source_type: Mapped[str] = mapped_column(String(20), default="synthetic")

class Transaction(Base):
    __tablename__ = "bond_transactions"
    __table_args__ = (UniqueConstraint("bond_id", "trade_date", "price", name="uq_bond_trade"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), index=True)
    trade_date: Mapped[str] = mapped_column(String(10), index=True)
    price: Mapped[float] = mapped_column(Float)
    volume: Mapped[float] = mapped_column(Float, default=0)
    source_type: Mapped[str] = mapped_column(String(20), default="synthetic")

class Valuation(Base):
    __tablename__ = "valuation_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), index=True)
    as_of_date: Mapped[str] = mapped_column(String(10))
    point_estimate: Mapped[float] = mapped_column(Float)
    dcf_estimate: Mapped[float] = mapped_column(Float)
    comparable_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_estimate: Mapped[float | None] = mapped_column(Float, nullable=True)
    lower_80: Mapped[float] = mapped_column(Float)
    upper_80: Mapped[float] = mapped_column(Float)
    lower_90: Mapped[float] = mapped_column(Float)
    upper_90: Mapped[float] = mapped_column(Float)
    lower_95: Mapped[float] = mapped_column(Float)
    upper_95: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(50), default="baseline-v1")
    calibration_version: Mapped[str] = mapped_column(String(50), default="split-conformal-v1")
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class Issuer(Base):
    __tablename__ = "issuers"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    sector: Mapped[str] = mapped_column(String(100), default="Other")

class MarketRate(Base):
    __tablename__ = "market_rates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    observation_date: Mapped[str] = mapped_column(String(10), index=True)
    tenor_years: Mapped[float] = mapped_column(Float)
    benchmark_yield: Mapped[float] = mapped_column(Float)
    source_type: Mapped[str] = mapped_column(String(20), default="unknown")

class CreditRating(Base):
    __tablename__ = "credit_ratings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), index=True)
    agency: Mapped[str] = mapped_column(String(100), default="Unknown")
    rating: Mapped[str] = mapped_column(String(8), index=True)
    rating_date: Mapped[str] = mapped_column(String(10))

class ComparableBond(Base):
    __tablename__ = "comparable_bonds"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    bond_id: Mapped[str] = mapped_column(String(64), index=True)
    comparable_bond_id: Mapped[str] = mapped_column(String(64), index=True)
    similarity_score: Mapped[float] = mapped_column(Float)

class DatasetRecord(Base):
    __tablename__ = "datasets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(250))
    provider: Mapped[str] = mapped_column(String(150), default="Unknown")
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_type: Mapped[str] = mapped_column(String(20), default="unknown")
    file_format: Mapped[str] = mapped_column(String(30), default="unknown")
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    access_status: Mapped[str] = mapped_column(String(50), default="unknown")
    limitations: Mapped[str] = mapped_column(String(1000), default="")
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class PreprocessingRun(Base):
    __tablename__ = "preprocessing_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quality_report: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class ModelRegistry(Base):
    __tablename__ = "model_registry"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_name: Mapped[str] = mapped_column(String(100))
    version: Mapped[str] = mapped_column(String(50), unique=True)
    metrics: Mapped[dict] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class CalibrationRun(Base):
    __tablename__ = "calibration_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(50))
    method: Mapped[str] = mapped_column(String(100))
    calibration_count: Mapped[int] = mapped_column(Integer)
    metrics: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class EvaluationResult(Base):
    __tablename__ = "evaluation_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(50))
    dataset_type: Mapped[str] = mapped_column(String(20))
    metrics: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str] = mapped_column(String(100))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[str] = mapped_column(String(32), server_default=func.now())
