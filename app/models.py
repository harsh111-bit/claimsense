from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    received: Mapped[str] = mapped_column(String(10))
    channel: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="received")  # received, needs_review, ready, approved, rejected, needs_human
    extraction: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    result: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    runs: Mapped[list["AIRun"]] = relationship(back_populates="claim", order_by="AIRun.id", cascade="all, delete-orphan")
    reviews: Mapped[list["Review"]] = relationship(back_populates="claim", order_by="Review.id", cascade="all, delete-orphan")


class AIRun(Base):
    """Audit trail: every model call with its output and whether it passed validation."""
    __tablename__ = "ai_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"))
    step: Mapped[str] = mapped_column(String(20))  # extract, flags
    attempt: Mapped[int] = mapped_column(default=0)
    model: Mapped[str] = mapped_column(String(60))
    output: Mapped[dict] = mapped_column(JSON)
    valid: Mapped[bool] = mapped_column(default=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=now)
    claim: Mapped[Claim] = relationship(back_populates="runs")


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(primary_key=True)
    claim_id: Mapped[str] = mapped_column(ForeignKey("claims.id"))
    decision: Mapped[str] = mapped_column(String(20))  # approved, rejected
    note: Mapped[str] = mapped_column(Text, default="")
    reviewer: Mapped[str] = mapped_column(String(60), default="reviewer")
    created_at: Mapped[datetime] = mapped_column(default=now)
    claim: Mapped[Claim] = relationship(back_populates="reviews")
