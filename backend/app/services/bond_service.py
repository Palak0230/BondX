from decimal import Decimal
from typing import Optional

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import EntityNotFoundError, InvalidFinancialInputError
from app.engine.calendar import normalize_business_day_convention, normalize_payment_calendar
from app.engine.cashflows import AmortizationType, BondTermSheet, CouponType
from app.engine.day_count import normalize_day_count
from app.engine.pricer import price_bond
from app.models.bond import Bond
from app.models.cashflow import CashFlowSchedule
from app.models.issuer import Issuer
from app.schemas.bond import BondCreate, BondTermSheetInput, BondUpdate


def term_sheet_from_input(inp: BondTermSheetInput) -> BondTermSheet:
    amort_list = None
    if inp.amortization_schedule:
        amort_list = [entry.model_dump(mode="json", exclude_none=True) for entry in inp.amortization_schedule]

    return BondTermSheet(
        face_value=Decimal(inp.face_value),
        redemption_value=Decimal(inp.redemption_value or inp.face_value),
        issue_date=inp.issue_date,
        settlement_date=inp.settlement_date,
        maturity_date=inp.maturity_date,
        coupon_rate=Decimal(inp.coupon_rate),
        coupon_frequency=inp.coupon_frequency,
        coupon_type=CouponType(inp.coupon_type.strip().upper()),
        floating_spread_bps=Decimal(inp.floating_spread_bps),
        benchmark_rate=Decimal(inp.benchmark_rate),
        day_count_convention=normalize_day_count(inp.day_count_convention),
        business_day_convention=normalize_business_day_convention(inp.business_day_convention),
        payment_calendar=normalize_payment_calendar(inp.payment_calendar),
        first_coupon_date=inp.first_coupon_date,
        last_coupon_date=inp.last_coupon_date,
        amortization_type=AmortizationType(inp.amortization_type.strip().upper()),
        amortization_schedule=amort_list,
    )


def term_sheet_from_model(bond: Bond) -> BondTermSheet:
    return BondTermSheet(
        face_value=Decimal(bond.face_value),
        redemption_value=Decimal(bond.redemption_value),
        issue_date=bond.issue_date,
        settlement_date=bond.settlement_date,
        maturity_date=bond.maturity_date,
        coupon_rate=Decimal(bond.coupon_rate),
        coupon_frequency=bond.coupon_frequency,
        coupon_type=CouponType(bond.coupon_type.strip().upper()),
        floating_spread_bps=Decimal(bond.floating_spread_bps),
        benchmark_rate=Decimal("0.04") if bond.coupon_type.upper() == "FLOATING" else Decimal("0"),
        day_count_convention=normalize_day_count(bond.day_count_convention),
        business_day_convention=normalize_business_day_convention(bond.business_day_convention),
        payment_calendar=normalize_payment_calendar(bond.payment_calendar),
        first_coupon_date=bond.first_coupon_date,
        last_coupon_date=bond.last_coupon_date,
        amortization_type=AmortizationType(bond.amortization_type.strip().upper()),
        amortization_schedule=bond.amortization_schedule,
    )


def _sync_bond_valuation_and_cashflows(db: Session, bond: Bond) -> None:
    ts = term_sheet_from_model(bond)
    valuation = price_bond(ts, float(bond.market_yield))
    bond.last_clean_price = valuation.clean_price
    bond.last_dirty_price = valuation.dirty_price

    # Replace persisted cash-flow rows for this bond
    db.query(CashFlowSchedule).filter(CashFlowSchedule.bond_id == bond.id).delete()
    for cf in valuation.cashflows:
        db.add(
            CashFlowSchedule(
                bond_id=bond.id,
                period_index=cf.period_index,
                payment_date=cf.payment_date,
                accrual_start_date=cf.accrual_start_date,
                accrual_end_date=cf.accrual_end_date,
                accrual_fraction=Decimal(str(round(cf.accrual_fraction, 10))),
                coupon_amount=cf.coupon_amount,
                principal_repayment=cf.principal_repayment,
                total_cash_flow=cf.total_cash_flow,
                discount_factor=Decimal(str(round(cf.discount_factor, 12))),
                present_value=cf.present_value,
                remaining_principal=cf.remaining_principal,
                is_stub=cf.is_stub,
            )
        )


def _get_or_create_issuer(db: Session, issuer_name: str, currency: str, bond_type: str) -> Issuer:
    issuer = db.scalar(select(Issuer).where(Issuer.name == issuer_name))
    if issuer is None:
        sector = "Sovereign" if bond_type.upper() == "GOVERNMENT" else "Corporate"
        country = "IN" if currency.upper() == "INR" else ("EU" if currency.upper() == "EUR" else "US")
        issuer = Issuer(name=issuer_name, sector=sector, country=country)
        db.add(issuer)
        db.flush()
    return issuer


def create_bond(db: Session, payload: BondCreate) -> Bond:
    existing = db.scalar(select(Bond).where(Bond.isin == payload.isin.strip().upper()))
    if existing is not None:
        raise InvalidFinancialInputError(f"Bond with ISIN '{payload.isin}' already exists.")

    ts = term_sheet_from_input(payload)
    # Pre-validate valuation before committing
    valuation = price_bond(ts, float(payload.market_yield))

    issuer = _get_or_create_issuer(db, payload.issuer_name.strip(), payload.currency, payload.bond_type)
    amort_list = (
        [entry.model_dump(mode="json", exclude_none=True) for entry in payload.amortization_schedule]
        if payload.amortization_schedule
        else None
    )

    bond = Bond(
        isin=payload.isin.strip().upper(),
        bond_name=payload.bond_name.strip(),
        issuer_id=issuer.id,
        issuer_name=payload.issuer_name.strip(),
        currency=payload.currency.strip().upper(),
        bond_type=payload.bond_type.strip().upper(),
        face_value=payload.face_value,
        redemption_value=payload.redemption_value or payload.face_value,
        issue_date=payload.issue_date,
        settlement_date=payload.settlement_date,
        maturity_date=payload.maturity_date,
        coupon_rate=payload.coupon_rate,
        coupon_frequency=payload.coupon_frequency,
        coupon_type=payload.coupon_type.strip().upper(),
        floating_spread_bps=payload.floating_spread_bps,
        benchmark_index=payload.benchmark_index,
        market_yield=payload.market_yield,
        day_count_convention=ts.day_count_convention.value,
        business_day_convention=ts.business_day_convention.value,
        payment_calendar=ts.payment_calendar.value,
        first_coupon_date=payload.first_coupon_date,
        last_coupon_date=payload.last_coupon_date,
        amortization_type=ts.amortization_type.value,
        amortization_schedule=amort_list,
        is_callable=payload.is_callable,
        call_price=payload.call_price,
        first_call_date=payload.first_call_date,
        is_puttable=payload.is_puttable,
        put_price=payload.put_price,
        is_synthetic=payload.is_synthetic,
        notes=payload.notes,
        last_clean_price=valuation.clean_price,
        last_dirty_price=valuation.dirty_price,
    )
    db.add(bond)
    db.flush()
    _sync_bond_valuation_and_cashflows(db, bond)
    db.commit()
    db.refresh(bond)
    return bond


def get_bond_or_404(db: Session, bond_id: int) -> Bond:
    bond = db.get(Bond, bond_id)
    if bond is None:
        raise EntityNotFoundError(f"Bond with id={bond_id} not found.")
    return bond


def list_bonds(
    db: Session,
    *,
    search: Optional[str] = None,
    currency: Optional[str] = None,
    bond_type: Optional[str] = None,
    coupon_type: Optional[str] = None,
    sort_by: str = "id",
    sort_dir: str = "asc",
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[Bond], int]:
    stmt = select(Bond)
    count_stmt = select(func.count(Bond.id))

    filters = []
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Bond.bond_name.ilike(pattern),
                Bond.isin.ilike(pattern),
                Bond.issuer_name.ilike(pattern),
            )
        )
    if currency:
        filters.append(Bond.currency == currency.strip().upper())
    if bond_type:
        filters.append(Bond.bond_type == bond_type.strip().upper())
    if coupon_type:
        filters.append(Bond.coupon_type == coupon_type.strip().upper())

    if filters:
        stmt = stmt.where(*filters)
        count_stmt = count_stmt.where(*filters)

    sort_col_map = {
        "id": Bond.id,
        "bond_name": Bond.bond_name,
        "isin": Bond.isin,
        "issuer_name": Bond.issuer_name,
        "coupon_rate": Bond.coupon_rate,
        "maturity_date": Bond.maturity_date,
        "market_yield": Bond.market_yield,
        "last_clean_price": Bond.last_clean_price,
    }
    sort_col = sort_col_map.get(sort_by, Bond.id)
    order_expr = desc(sort_col) if sort_dir.lower() == "desc" else asc(sort_col)

    total = int(db.scalar(count_stmt) or 0)
    offset = max(0, (page - 1) * page_size)
    items = list(db.scalars(stmt.order_by(order_expr).offset(offset).limit(page_size)).all())
    return items, total


def update_bond(db: Session, bond_id: int, payload: BondUpdate) -> Bond:
    bond = get_bond_or_404(db, bond_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key in ("currency", "bond_type") and isinstance(value, str):
            value = value.strip().upper()
        setattr(bond, key, value)

    _sync_bond_valuation_and_cashflows(db, bond)
    db.commit()
    db.refresh(bond)
    return bond


def delete_bond(db: Session, bond_id: int) -> None:
    bond = get_bond_or_404(db, bond_id)
    db.delete(bond)
    db.commit()
