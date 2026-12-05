from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class PricingCalculation(Base):
    __tablename__ = "pricing_calculations"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    bond_id: Mapped[int | None] = mapped_column(
        ForeignKey("bonds.id", ondelete="SET NULL"),
        nullable=True,
    )
    bond_identifier: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    input_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    clean_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    dirty_price: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    accrued_interest: Mapped[Decimal | None] = mapped_column(Numeric(20, 6), nullable=True)
    ytm: Mapped[Decimal | None] = mapped_column(Numeric(14, 8), nullable=True)

    macaulay_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    modified_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    dollar_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    dv01: Mapped[float | None] = mapped_column(Float, nullable=True)
    convexity: Mapped[float | None] = mapped_column(Float, nullable=True)

    solver_iterations: Mapped[int | None] = mapped_column(Integer, nullable=True)
    solver_converged: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    pricing_residual: Mapped[float | None] = mapped_column(Float, nullable=True)

    latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="SUCCESS")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    calculation_type: Mapped[str] = mapped_column(String(32), nullable=False, default="PRICE")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    bond = relationship("Bond", back_populates="calculations")

    __table_args__ = (
        Index("ix_pricing_calcs_created_at", "created_at"),
        Index("ix_pricing_calcs_status", "status"),
    )
