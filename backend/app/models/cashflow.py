from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class CashFlowSchedule(Base):
    __tablename__ = "cashflow_schedules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    bond_id: Mapped[int] = mapped_column(ForeignKey("bonds.id", ondelete="CASCADE"), nullable=False)
    period_index: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    accrual_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    accrual_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    accrual_fraction: Mapped[Decimal] = mapped_column(Numeric(16, 10), nullable=False)
    coupon_amount: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    principal_repayment: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    total_cash_flow: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    discount_factor: Mapped[Decimal] = mapped_column(Numeric(18, 12), nullable=False)
    present_value: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    remaining_principal: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    is_stub: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    bond = relationship("Bond", back_populates="cashflows")

    __table_args__ = (
        Index("ix_cashflow_schedules_bond_period", "bond_id", "period_index"),
    )
