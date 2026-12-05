"""Initial BondX schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-05
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "issuers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("ticker", sa.String(length=32), nullable=True),
        sa.Column("sector", sa.String(length=64), nullable=False),
        sa.Column("country", sa.String(length=64), nullable=False),
        sa.Column("credit_rating", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.create_index("ix_issuers_sector", "issuers", ["sector"])

    op.create_table(
        "bonds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("isin", sa.String(length=32), nullable=False),
        sa.Column("bond_name", sa.String(length=200), nullable=False),
        sa.Column("issuer_id", sa.Integer(), nullable=True),
        sa.Column("issuer_name", sa.String(length=160), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("bond_type", sa.String(length=32), nullable=False),
        sa.Column("face_value", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("redemption_value", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("settlement_date", sa.Date(), nullable=False),
        sa.Column("maturity_date", sa.Date(), nullable=False),
        sa.Column("coupon_rate", sa.Numeric(precision=14, scale=8), nullable=False),
        sa.Column("coupon_frequency", sa.Integer(), nullable=False),
        sa.Column("coupon_type", sa.String(length=24), nullable=False),
        sa.Column("floating_spread_bps", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("benchmark_index", sa.String(length=48), nullable=True),
        sa.Column("market_yield", sa.Numeric(precision=14, scale=8), nullable=False),
        sa.Column("day_count_convention", sa.String(length=24), nullable=False),
        sa.Column("business_day_convention", sa.String(length=24), nullable=False),
        sa.Column("payment_calendar", sa.String(length=24), nullable=False),
        sa.Column("first_coupon_date", sa.Date(), nullable=True),
        sa.Column("last_coupon_date", sa.Date(), nullable=True),
        sa.Column("amortization_type", sa.String(length=24), nullable=False),
        sa.Column("amortization_schedule", sa.JSON(), nullable=True),
        sa.Column("is_callable", sa.Boolean(), nullable=False),
        sa.Column("call_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("first_call_date", sa.Date(), nullable=True),
        sa.Column("is_puttable", sa.Boolean(), nullable=False),
        sa.Column("put_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("last_clean_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("last_dirty_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["issuer_id"], ["issuers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("isin"),
    )
    op.create_index("ix_bonds_isin", "bonds", ["isin"], unique=True)
    op.create_index("ix_bonds_currency_type", "bonds", ["currency", "bond_type"])
    op.create_index("ix_bonds_maturity_date", "bonds", ["maturity_date"])
    op.create_index("ix_bonds_issuer_name", "bonds", ["issuer_name"])

    op.create_table(
        "cashflow_schedules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bond_id", sa.Integer(), nullable=False),
        sa.Column("period_index", sa.Integer(), nullable=False),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("accrual_start_date", sa.Date(), nullable=False),
        sa.Column("accrual_end_date", sa.Date(), nullable=False),
        sa.Column("accrual_fraction", sa.Numeric(precision=16, scale=10), nullable=False),
        sa.Column("coupon_amount", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("principal_repayment", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("total_cash_flow", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("discount_factor", sa.Numeric(precision=18, scale=12), nullable=False),
        sa.Column("present_value", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("remaining_principal", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("is_stub", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cashflow_schedules_bond_period", "cashflow_schedules", ["bond_id", "period_index"])

    op.create_table(
        "yield_curves",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("curve_date", sa.Date(), nullable=False),
        sa.Column("interpolation_method", sa.String(length=32), nullable=False),
        sa.Column("data_source", sa.String(length=120), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_yield_curves_currency_date", "yield_curves", ["currency", "curve_date"])

    op.create_table(
        "market_observations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("yield_curve_id", sa.Integer(), nullable=False),
        sa.Column("tenor_years", sa.Numeric(precision=12, scale=6), nullable=False),
        sa.Column("tenor_label", sa.String(length=16), nullable=False),
        sa.Column("yield_rate", sa.Numeric(precision=14, scale=8), nullable=False),
        sa.Column("discount_factor", sa.Numeric(precision=18, scale=12), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["yield_curve_id"], ["yield_curves.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_obs_curve_tenor", "market_observations", ["yield_curve_id", "tenor_years"])

    op.create_table(
        "pricing_calculations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("bond_id", sa.Integer(), nullable=True),
        sa.Column("bond_identifier", sa.String(length=64), nullable=True),
        sa.Column("request_hash", sa.String(length=64), nullable=False),
        sa.Column("input_payload", sa.JSON(), nullable=False),
        sa.Column("clean_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("dirty_price", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("accrued_interest", sa.Numeric(precision=20, scale=6), nullable=True),
        sa.Column("ytm", sa.Numeric(precision=14, scale=8), nullable=True),
        sa.Column("macaulay_duration", sa.Float(), nullable=True),
        sa.Column("modified_duration", sa.Float(), nullable=True),
        sa.Column("dollar_duration", sa.Float(), nullable=True),
        sa.Column("dv01", sa.Float(), nullable=True),
        sa.Column("convexity", sa.Float(), nullable=True),
        sa.Column("solver_iterations", sa.Integer(), nullable=True),
        sa.Column("solver_converged", sa.Boolean(), nullable=True),
        sa.Column("pricing_residual", sa.Float(), nullable=True),
        sa.Column("latency_ms", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("calculation_type", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pricing_calcs_hash", "pricing_calculations", ["request_hash"])
    op.create_index("ix_pricing_calcs_created_at", "pricing_calculations", ["created_at"])
    op.create_index("ix_pricing_calcs_status", "pricing_calculations", ["status"])

    op.create_table(
        "portfolios",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("base_currency", sa.String(length=8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "portfolio_holdings",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("portfolio_id", sa.Integer(), nullable=False),
        sa.Column("bond_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["portfolio_id"], ["portfolios.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_portfolio_holdings_portfolio_bond", "portfolio_holdings", ["portfolio_id", "bond_id"])

    op.create_table(
        "simulation_scenarios",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("scenario_type", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("bond_id", sa.Integer(), nullable=True),
        sa.Column("parameters", sa.JSON(), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["bond_id"], ["bonds.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_sim_scenarios_type", "simulation_scenarios", ["scenario_type"])

    op.create_table(
        "benchmark_results",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("run_name", sa.String(length=120), nullable=False),
        sa.Column("workload_size", sa.Integer(), nullable=False),
        sa.Column("engine_mode", sa.String(length=48), nullable=False),
        sa.Column("total_time_ms", sa.Float(), nullable=False),
        sa.Column("throughput_bonds_per_sec", sa.Float(), nullable=False),
        sa.Column("p50_ms", sa.Float(), nullable=False),
        sa.Column("p95_ms", sa.Float(), nullable=False),
        sa.Column("p99_ms", sa.Float(), nullable=False),
        sa.Column("memory_mb", sa.Float(), nullable=False),
        sa.Column("environment_info", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_benchmarks_created_at", "benchmark_results", ["created_at"])


def downgrade() -> None:
    op.drop_table("benchmark_results")
    op.drop_table("simulation_scenarios")
    op.drop_table("portfolio_holdings")
    op.drop_table("portfolios")
    op.drop_table("pricing_calculations")
    op.drop_table("market_observations")
    op.drop_table("yield_curves")
    op.drop_table("cashflow_schedules")
    op.drop_table("bonds")
    op.drop_table("issuers")
