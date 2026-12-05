from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload

from app.analytics.elasticity import analyze_demand_elasticity
from app.analytics.portfolio import PortfolioInputHolding, analyze_portfolio
from app.analytics.risk import compute_risk_metrics
from app.core.auth import UserRole, get_current_user, require_roles
from app.core.exceptions import EntityNotFoundError, InvalidFinancialInputError
from app.models.user import User
from app.database.session import get_db
from app.engine.pricer import price_bond_raw
from app.market.curves import (
    CurvePoint,
    InterpolationMethod,
    build_interpolated_grid,
    discount_factor_from_yield,
    normalize_interpolation,
)
from app.models.bond import Bond
from app.models.calculation import PricingCalculation
from app.models.market import MarketObservation, YieldCurve
from app.models.portfolio import Portfolio, PortfolioHolding
from app.models.simulation import BenchmarkResult, SimulationScenario
from app.schemas.analytics import (
    BenchmarkResultResponse,
    CalculationHistoryItem,
    CashFlowBucketResponse,
    DemandCurvePointResponse,
    DemandElasticityRequest,
    DemandElasticityResponse,
    OverviewStatsResponse,
    PortfolioAnalyticsRequest,
    PortfolioAnalyticsResponse,
    PortfolioHoldingResponse,
    PriceYieldPointOutput,
    RateShockOutput,
    RateShockSimulationRequest,
    RateShockSimulationResponse,
    RiskAnalyticsRequest,
    RiskAnalyticsResponse,
    YieldCurveCreate,
    YieldCurvePointResponse,
    YieldCurveResponse,
)
from app.schemas.bond import BondCreate, BondListResponse, BondResponse, BondUpdate
from app.schemas.pricing import (
    BatchPricingRequest,
    BatchPricingResponse,
    PriceCalculationRequest,
    PriceCalculationResponse,
    YTMRequest,
    YTMResponse,
)
from app.services.bond_service import (
    create_bond,
    delete_bond,
    get_bond_or_404,
    list_bonds,
    term_sheet_from_input,
    term_sheet_from_model,
    update_bond,
)
from app.services.pricing_service import (
    calculate_price_and_record,
    calculate_ytm_and_record,
    parse_csv_bytes_to_records,
    run_batch_pricing,
)

router = APIRouter()


def _resolve_term_sheet_and_yield(
    db: Session,
    *,
    bond_id: Optional[int],
    term_sheet_input: Any,
    market_yield: Optional[float],
):
    if bond_id is not None:
        bond = get_bond_or_404(db, bond_id)
        ts = term_sheet_from_model(bond)
        y = float(market_yield) if market_yield is not None else float(bond.market_yield)
        return bond, ts, y
    if term_sheet_input is None or market_yield is None:
        raise InvalidFinancialInputError("Provide either bond_id or (term_sheet and market_yield).")
    return None, term_sheet_from_input(term_sheet_input), float(market_yield)


def _serialize_yield_curve(curve: YieldCurve) -> YieldCurveResponse:
    pts = [
        CurvePoint(
            tenor_years=float(obs.tenor_years),
            tenor_label=obs.tenor_label,
            yield_rate=float(obs.yield_rate),
            discount_factor=float(obs.discount_factor),
        )
        for obs in sorted(curve.observations, key=lambda o: float(o.tenor_years))
    ]
    grid_tenors = [0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0, 30.0]
    grid = build_interpolated_grid(pts, grid_tenors, method=curve.interpolation_method) if pts else []
    return YieldCurveResponse(
        id=curve.id,
        name=curve.name,
        currency=curve.currency,
        curve_date=curve.curve_date,
        interpolation_method=curve.interpolation_method,
        data_source=curve.data_source,
        is_synthetic=curve.is_synthetic,
        observations=[
            YieldCurvePointResponse(
                tenor_years=p.tenor_years,
                tenor_label=p.tenor_label,
                yield_rate=p.yield_rate,
                discount_factor=p.discount_factor,
            )
            for p in pts
        ],
        interpolated_grid=[
            YieldCurvePointResponse(
                tenor_years=p.tenor_years,
                tenor_label=p.tenor_label,
                yield_rate=p.yield_rate,
                discount_factor=p.discount_factor,
            )
            for p in grid
        ],
    )


# ------------------------------------------------------------------
# Public Landing Page Preview Summary
# ------------------------------------------------------------------


@router.get("/public/summary", tags=["Public"])
def public_landing_summary(db: Session = Depends(get_db)):
    total_bonds = int(db.scalar(select(func.count(Bond.id))) or 0)
    total_portfolio_val = 0.0
    first_portfolio = db.scalar(
        select(Portfolio).options(selectinload(Portfolio.holdings)).limit(1)
    )
    if first_portfolio and first_portfolio.holdings:
        for h in first_portfolio.holdings:
            b = db.get(Bond, h.bond_id)
            if b is not None:
                try:
                    dirty, _, _, _, _ = price_bond_raw(term_sheet_from_model(b), float(b.market_yield))
                    total_portfolio_val += dirty * float(h.quantity)
                except Exception:
                    pass

    primary_bond = db.scalar(select(Bond).order_by(Bond.id).limit(1))
    bench_clean = 98.858
    bench_ytm = 0.044
    bench_dur = 7.438
    if primary_bond is not None:
        try:
            risk = compute_risk_metrics(term_sheet_from_model(primary_bond), float(primary_bond.market_yield))
            bench_clean = round(risk.base_clean_price, 3)
            bench_ytm = float(primary_bond.market_yield)
            bench_dur = round(risk.modified_duration, 3)
        except Exception:
            pass

    return {
        "total_bonds": total_bonds,
        "portfolio_value": round(total_portfolio_val, 2),
        "benchmark_clean_price": bench_clean,
        "benchmark_ytm": bench_ytm,
        "benchmark_mod_duration": bench_dur,
    }


# ------------------------------------------------------------------
# Bond Instrument CRUD
# ------------------------------------------------------------------


@router.post("/bonds", response_model=BondResponse, status_code=201, tags=["Bonds"])
def create_bond_endpoint(
    payload: BondCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    return create_bond(db, payload)


@router.get("/bonds", response_model=BondListResponse, tags=["Bonds"])
def list_bonds_endpoint(
    search: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default=None),
    bond_type: Optional[str] = Query(default=None),
    coupon_type: Optional[str] = Query(default=None),
    sort_by: str = Query(default="id"),
    sort_dir: str = Query(default="asc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    items, total = list_bonds(
        db,
        search=search,
        currency=currency,
        bond_type=bond_type,
        coupon_type=coupon_type,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    return BondListResponse(items=items, total=total, page=page, page_size=page_size)


@router.get("/bonds/{bond_id}", response_model=BondResponse, tags=["Bonds"])
def get_bond_endpoint(
    bond_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return get_bond_or_404(db, bond_id)


@router.put("/bonds/{bond_id}", response_model=BondResponse, tags=["Bonds"])
def update_bond_endpoint(
    bond_id: int,
    payload: BondUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    return update_bond(db, bond_id, payload)


@router.delete("/bonds/{bond_id}", status_code=204, tags=["Bonds"])
def delete_bond_endpoint(
    bond_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN)),
):
    delete_bond(db, bond_id)
    return None


@router.get("/bonds/{bond_id}/cashflows", response_model=PriceCalculationResponse, tags=["Bonds"])
def get_bond_cashflows_endpoint(
    bond_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    return calculate_price_and_record(
        db,
        PriceCalculationRequest(bond_id=bond_id, persist_history=False),
    )


# ------------------------------------------------------------------
# Pricing & YTM Solver & Batch Processing
# ------------------------------------------------------------------


@router.post("/pricing/calculate", response_model=PriceCalculationResponse, tags=["Pricing"])
def calculate_price_endpoint(
    req: PriceCalculationRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    return calculate_price_and_record(db, req)


@router.post("/pricing/yield", response_model=YTMResponse, tags=["Pricing"])
def calculate_ytm_endpoint(
    req: YTMRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    return calculate_ytm_and_record(db, req)


@router.post("/pricing/batch", response_model=BatchPricingResponse, tags=["Pricing"])
def batch_pricing_endpoint(
    req: BatchPricingRequest,
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    return run_batch_pricing(
        req.records,
        mode=req.mode,
        output_precision=req.output_precision,
    )


@router.post("/pricing/batch-csv", response_model=BatchPricingResponse, tags=["Pricing"])
async def batch_csv_upload_endpoint(
    file: UploadFile = File(...),
    mode: str = Query(default="optimized", pattern="^(optimized|reference)$"),
    output_precision: int = Query(default=6, ge=0, le=10),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    content = await file.read()
    records = parse_csv_bytes_to_records(content)
    return run_batch_pricing(records, mode=mode, output_precision=output_precision)


# ------------------------------------------------------------------
# Risk & Portfolio Analytics
# ------------------------------------------------------------------


def _to_risk_response(risk) -> RiskAnalyticsResponse:
    return RiskAnalyticsResponse(
        base_clean_price=risk.base_clean_price,
        base_dirty_price=risk.base_dirty_price,
        accrued_interest=risk.accrued_interest,
        market_yield=risk.market_yield,
        compounding_frequency=risk.compounding_frequency,
        macaulay_duration=risk.macaulay_duration,
        modified_duration=risk.modified_duration,
        dollar_duration=risk.dollar_duration,
        dv01=risk.dv01,
        analytical_dv01=risk.analytical_dv01,
        convexity=risk.convexity,
        shock_scenarios=[
            RateShockOutput(
                shock_bps=s.shock_bps,
                shocked_yield=s.shocked_yield,
                base_dirty_price=s.base_dirty_price,
                shocked_dirty_price=s.shocked_dirty_price,
                shocked_clean_price=s.shocked_clean_price,
                actual_price_change=s.actual_price_change,
                actual_pct_change=s.actual_pct_change,
                duration_approx_change=s.duration_approx_change,
                duration_convexity_approx_change=s.duration_convexity_approx_change,
                approximation_error=s.approximation_error,
            )
            for s in risk.shock_scenarios
        ],
        price_yield_curve=[
            PriceYieldPointOutput(
                yield_rate=pt.yield_rate,
                yield_bps_delta=pt.yield_bps_delta,
                clean_price=pt.clean_price,
                dirty_price=pt.dirty_price,
            )
            for pt in risk.price_yield_curve
        ],
    )


@router.post("/analytics/duration", response_model=RiskAnalyticsResponse, tags=["Analytics"])
def analytics_duration_endpoint(
    req: RiskAnalyticsRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    _, ts, y = _resolve_term_sheet_and_yield(
        db, bond_id=req.bond_id, term_sheet_input=req.term_sheet, market_yield=req.market_yield
    )
    risk = compute_risk_metrics(ts, y, compounding_frequency=req.compounding_frequency)
    return _to_risk_response(risk)


@router.post("/analytics/convexity", response_model=RiskAnalyticsResponse, tags=["Analytics"])
def analytics_convexity_endpoint(
    req: RiskAnalyticsRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    _, ts, y = _resolve_term_sheet_and_yield(
        db, bond_id=req.bond_id, term_sheet_input=req.term_sheet, market_yield=req.market_yield
    )
    risk = compute_risk_metrics(ts, y, compounding_frequency=req.compounding_frequency)
    return _to_risk_response(risk)


@router.post("/analytics/dv01", response_model=RiskAnalyticsResponse, tags=["Analytics"])
def analytics_dv01_endpoint(
    req: RiskAnalyticsRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    _, ts, y = _resolve_term_sheet_and_yield(
        db, bond_id=req.bond_id, term_sheet_input=req.term_sheet, market_yield=req.market_yield
    )
    risk = compute_risk_metrics(ts, y, compounding_frequency=req.compounding_frequency)
    return _to_risk_response(risk)


@router.post("/analytics/portfolio", response_model=PortfolioAnalyticsResponse, tags=["Analytics"])
def analytics_portfolio_endpoint(
    req: PortfolioAnalyticsRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    holding_inputs: List[PortfolioInputHolding] = []
    for h in req.holdings:
        bond = get_bond_or_404(db, h.bond_id)
        holding_inputs.append(
            PortfolioInputHolding(
                bond_id=bond.id,
                isin=bond.isin,
                bond_name=bond.bond_name,
                currency=bond.currency,
                term_sheet=term_sheet_from_model(bond),
                market_yield=float(bond.market_yield),
                quantity=h.quantity,
            )
        )

    res = analyze_portfolio(holding_inputs)
    portfolio_id: Optional[int] = None
    if req.save_portfolio and req.portfolio_name:
        existing = db.scalar(select(Portfolio).where(Portfolio.name == req.portfolio_name.strip()))
        if existing is not None:
            portfolio = existing
            db.query(PortfolioHolding).filter(PortfolioHolding.portfolio_id == portfolio.id).delete()
        else:
            portfolio = Portfolio(
                name=req.portfolio_name.strip(),
                base_currency=req.base_currency.upper(),
                description="User-configured BondX portfolio",
            )
            db.add(portfolio)
            db.flush()
        for h in req.holdings:
            db.add(
                PortfolioHolding(
                    portfolio_id=portfolio.id,
                    bond_id=h.bond_id,
                    quantity=Decimal(str(h.quantity)),
                )
            )
        db.commit()
        portfolio_id = portfolio.id

    return PortfolioAnalyticsResponse(
        portfolio_id=portfolio_id,
        portfolio_name=req.portfolio_name or "Ad-Hoc Institutional Portfolio",
        total_market_value=res.total_market_value,
        total_clean_value=res.total_clean_value,
        total_accrued_interest=res.total_accrued_interest,
        weighted_average_coupon=res.weighted_average_coupon,
        weighted_average_yield=res.weighted_average_yield,
        portfolio_macaulay_duration=res.portfolio_macaulay_duration,
        portfolio_modified_duration=res.portfolio_modified_duration,
        portfolio_convexity=res.portfolio_convexity,
        portfolio_dv01=res.portfolio_dv01,
        holdings=[
            PortfolioHoldingResponse(
                bond_id=item.bond_id,
                isin=item.isin,
                bond_name=item.bond_name,
                currency=item.currency,
                quantity=item.quantity,
                clean_price=item.clean_price,
                dirty_price=item.dirty_price,
                accrued_interest=item.accrued_interest,
                market_value=item.market_value,
                weight=item.weight,
                coupon_rate=item.coupon_rate,
                market_yield=item.market_yield,
                macaulay_duration=item.macaulay_duration,
                modified_duration=item.modified_duration,
                convexity=item.convexity,
                dv01=item.dv01,
            )
            for item in res.holdings
        ],
        cashflow_distribution=[
            CashFlowBucketResponse(
                period_label=b.period_label,
                coupon_total=b.coupon_total,
                principal_total=b.principal_total,
                total_cash_flow=b.total_cash_flow,
            )
            for b in res.cashflow_distribution
        ],
    )


@router.get("/analytics/portfolios", response_model=List[PortfolioAnalyticsResponse], tags=["Analytics"])
def list_portfolios_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    portfolios = list(
        db.scalars(select(Portfolio).options(selectinload(Portfolio.holdings))).all()
    )
    output: List[PortfolioAnalyticsResponse] = []
    for p in portfolios:
        if not p.holdings:
            continue
        holding_inputs = []
        for h in p.holdings:
            bond = db.get(Bond, h.bond_id)
            if bond is None:
                continue
            holding_inputs.append(
                PortfolioInputHolding(
                    bond_id=bond.id,
                    isin=bond.isin,
                    bond_name=bond.bond_name,
                    currency=bond.currency,
                    term_sheet=term_sheet_from_model(bond),
                    market_yield=float(bond.market_yield),
                    quantity=float(h.quantity),
                )
            )
        if not holding_inputs:
            continue
        res = analyze_portfolio(holding_inputs)
        output.append(
            PortfolioAnalyticsResponse(
                portfolio_id=p.id,
                portfolio_name=p.name,
                total_market_value=res.total_market_value,
                total_clean_value=res.total_clean_value,
                total_accrued_interest=res.total_accrued_interest,
                weighted_average_coupon=res.weighted_average_coupon,
                weighted_average_yield=res.weighted_average_yield,
                portfolio_macaulay_duration=res.portfolio_macaulay_duration,
                portfolio_modified_duration=res.portfolio_modified_duration,
                portfolio_convexity=res.portfolio_convexity,
                portfolio_dv01=res.portfolio_dv01,
                holdings=[
                    PortfolioHoldingResponse(
                        bond_id=item.bond_id,
                        isin=item.isin,
                        bond_name=item.bond_name,
                        currency=item.currency,
                        quantity=item.quantity,
                        clean_price=item.clean_price,
                        dirty_price=item.dirty_price,
                        accrued_interest=item.accrued_interest,
                        market_value=item.market_value,
                        weight=item.weight,
                        coupon_rate=item.coupon_rate,
                        market_yield=item.market_yield,
                        macaulay_duration=item.macaulay_duration,
                        modified_duration=item.modified_duration,
                        convexity=item.convexity,
                        dv01=item.dv01,
                    )
                    for item in res.holdings
                ],
                cashflow_distribution=[
                    CashFlowBucketResponse(
                        period_label=b.period_label,
                        coupon_total=b.coupon_total,
                        principal_total=b.principal_total,
                        total_cash_flow=b.total_cash_flow,
                    )
                    for b in res.cashflow_distribution
                ],
            )
        )
    return output


# ------------------------------------------------------------------
# Market Data & Yield Curves
# ------------------------------------------------------------------


@router.get("/market/yield-curves", response_model=List[YieldCurveResponse], tags=["Market Data"])
def list_yield_curves_endpoint(
    currency: Optional[str] = Query(default=None),
    interpolation_method: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    stmt = select(YieldCurve).options(selectinload(YieldCurve.observations)).order_by(desc(YieldCurve.curve_date))
    if currency:
        stmt = stmt.where(YieldCurve.currency == currency.strip().upper())
    curves = list(db.scalars(stmt).all())
    if interpolation_method:
        norm_interp = normalize_interpolation(interpolation_method)
        for c in curves:
            c.interpolation_method = norm_interp.value
    return [_serialize_yield_curve(c) for c in curves]


@router.post("/market/yield-curves", response_model=YieldCurveResponse, status_code=201, tags=["Market Data"])
def create_yield_curve_endpoint(
    payload: YieldCurveCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    interp = normalize_interpolation(payload.interpolation_method)
    curve = YieldCurve(
        name=payload.name.strip(),
        currency=payload.currency.strip().upper(),
        curve_date=payload.curve_date,
        interpolation_method=interp.value,
        data_source=payload.data_source,
        is_synthetic=payload.is_synthetic,
    )
    db.add(curve)
    db.flush()
    for pt in sorted(payload.points, key=lambda x: x.tenor_years):
        df = discount_factor_from_yield(pt.yield_rate, pt.tenor_years)
        db.add(
            MarketObservation(
                yield_curve_id=curve.id,
                tenor_years=Decimal(str(pt.tenor_years)),
                tenor_label=pt.tenor_label.strip(),
                yield_rate=Decimal(str(pt.yield_rate)),
                discount_factor=Decimal(str(round(df, 12))),
            )
        )
    db.commit()
    loaded = db.scalar(
        select(YieldCurve).options(selectinload(YieldCurve.observations)).where(YieldCurve.id == curve.id)
    )
    assert loaded is not None
    return _serialize_yield_curve(loaded)


# ------------------------------------------------------------------
# Simulations: Rate Shocks & Price Elasticity of Demand
# ------------------------------------------------------------------


@router.post("/simulation/rate-shock", response_model=RateShockSimulationResponse, tags=["Simulation"])
def simulate_rate_shock_endpoint(
    req: RateShockSimulationRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    bond, ts, base_y = _resolve_term_sheet_and_yield(
        db, bond_id=req.bond_id, term_sheet_input=req.term_sheet, market_yield=req.base_yield
    )
    shocked_y = base_y + (req.shock_bps / 10000.0)
    before = compute_risk_metrics(ts, base_y)
    after = compute_risk_metrics(ts, shocked_y)

    price_chg = after.base_dirty_price - before.base_dirty_price
    pct_chg = (price_chg / before.base_dirty_price) * 100.0 if before.base_dirty_price else 0.0

    resp = RateShockSimulationResponse(
        bond_id=bond.id if bond else None,
        base_yield=base_y,
        shock_bps=req.shock_bps,
        shocked_yield=shocked_y,
        before_clean_price=before.base_clean_price,
        before_dirty_price=before.base_dirty_price,
        after_clean_price=after.base_clean_price,
        after_dirty_price=after.base_dirty_price,
        price_change=price_chg,
        pct_change=pct_chg,
        before_duration=before.modified_duration,
        after_duration=after.modified_duration,
        before_convexity=before.convexity,
        after_convexity=after.convexity,
        before_dv01=before.dv01,
        after_dv01=after.dv01,
    )

    db.add(
        SimulationScenario(
            scenario_type="RATE_SHOCK",
            name=f"Rate Shock {req.shock_bps:+d} bps",
            bond_id=bond.id if bond else None,
            parameters=req.model_dump(mode="json"),
            results=resp.model_dump(mode="json"),
            is_simulated=True,
        )
    )
    db.commit()
    return resp


@router.post("/simulation/demand-elasticity", response_model=DemandElasticityResponse, tags=["Simulation"])
def simulate_demand_elasticity_endpoint(
    req: DemandElasticityRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.QUANT_ANALYST)),
):
    res = analyze_demand_elasticity(
        base_price=req.base_price,
        base_demand=req.base_demand,
        price_change_pct=req.price_change_pct,
        demand_change_pct=req.demand_change_pct,
        new_price=req.new_price,
        new_demand=req.new_demand,
        assumed_elasticity=req.assumed_elasticity,
        market_scenario=req.market_scenario,
        demand_model=req.demand_model,
    )
    resp = DemandElasticityResponse(
        base_price=res.base_price,
        base_demand=res.base_demand,
        new_price=res.new_price,
        new_demand=res.new_demand,
        pct_price_change=res.pct_price_change,
        pct_demand_change=res.pct_demand_change,
        elasticity_coefficient=res.elasticity_coefficient,
        classification=res.classification,
        market_scenario=res.market_scenario,
        demand_model=res.demand_model,
        is_simulated=res.is_simulated,
        disclaimer=res.disclaimer,
        demand_curve=[
            DemandCurvePointResponse(
                price=pt.price,
                estimated_demand=pt.estimated_demand,
                pct_price_change=pt.pct_price_change,
                pct_demand_change=pt.pct_demand_change,
                elasticity_coefficient=pt.elasticity_coefficient,
                notional_demand_value=pt.notional_demand_value,
            )
            for pt in res.demand_curve
        ],
    )
    db.add(
        SimulationScenario(
            scenario_type="DEMAND_ELASTICITY",
            name=req.market_scenario,
            parameters=req.model_dump(mode="json"),
            results={"elasticity": res.elasticity_coefficient, "classification": res.classification},
            is_simulated=True,
        )
    )
    db.commit()
    return resp


# ------------------------------------------------------------------
# Overview, Calculation History & Benchmarks
# ------------------------------------------------------------------


@router.get("/history", response_model=List[CalculationHistoryItem], tags=["History"])
def get_history_endpoint(
    limit: int = Query(default=50, ge=1, le=500),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    stmt = select(PricingCalculation).order_by(desc(PricingCalculation.created_at)).limit(limit)
    if status:
        stmt = stmt.where(PricingCalculation.status == status.strip().upper())
    rows = list(db.scalars(stmt).all())
    return [
        CalculationHistoryItem(
            id=r.id,
            bond_id=r.bond_id,
            bond_identifier=r.bond_identifier,
            calculation_type=r.calculation_type,
            clean_price=float(r.clean_price) if r.clean_price is not None else None,
            dirty_price=float(r.dirty_price) if r.dirty_price is not None else None,
            accrued_interest=float(r.accrued_interest) if r.accrued_interest is not None else None,
            ytm=float(r.ytm) if r.ytm is not None else None,
            modified_duration=r.modified_duration,
            convexity=r.convexity,
            dv01=r.dv01,
            latency_ms=r.latency_ms,
            status=r.status,
            error_message=r.error_message,
            input_payload=r.input_payload,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/benchmarks", response_model=List[BenchmarkResultResponse], tags=["Benchmarks"])
def get_benchmarks_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = list(
        db.scalars(select(BenchmarkResult).order_by(desc(BenchmarkResult.created_at)).limit(100)).all()
    )
    return [
        BenchmarkResultResponse(
            id=r.id,
            run_name=r.run_name,
            workload_size=r.workload_size,
            engine_mode=r.engine_mode,
            total_time_ms=r.total_time_ms,
            throughput_bonds_per_sec=r.throughput_bonds_per_sec,
            p50_ms=r.p50_ms,
            p95_ms=r.p95_ms,
            p99_ms=r.p99_ms,
            memory_mb=r.memory_mb,
            environment_info=r.environment_info,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/benchmarks/run", response_model=List[BenchmarkResultResponse], tags=["Benchmarks"])
def run_live_benchmark_endpoint(
    workload_size: int = Query(default=1000, ge=100, le=10000),
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN)),
):
    """Run an actual live comparison benchmark (Reference vs. Optimized) and store real measured metrics."""
    import os
    import platform
    import statistics
    import time
    import psutil

    sample_records: List[Dict[str, Any]] = []
    for i in range(workload_size):
        sample_records.append(
            {
                "isin": f"BENCH-{i}",
                "face_value": 100.0,
                "redemption_value": 100.0,
                "issue_date": "2026-01-15",
                "settlement_date": "2026-12-05",
                "maturity_date": f"{2028 + (i % 15)}-01-15",
                "coupon_rate": 0.03 + (i % 6) * 0.005,
                "coupon_frequency": 2,
                "coupon_type": "FIXED",
                "market_yield": 0.04 + (i % 5) * 0.004,
                "day_count_convention": "ACT/ACT_ICMA",
                "business_day_convention": "MODIFIED_FOLLOWING",
                "payment_calendar": "US_GOVT",
                "amortization_type": "BULLET",
            }
        )

    proc = psutil.Process(os.getpid())
    env_info = {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": os.cpu_count() or 1,
    }

    saved: List[BenchmarkResultResponse] = []
    for mode in ("reference", "optimized"):
        rss_before = proc.memory_info().rss / (1024 * 1024)
        # Measure chunked per-100 latencies plus total run latency
        t0 = time.perf_counter()
        _ = run_batch_pricing(sample_records, mode=mode)
        total_ms = (time.perf_counter() - t0) * 1000.0
        rss_after = proc.memory_info().rss / (1024 * 1024)

        # Sample 20 single-bond timings for p50/p95/p99
        single_latencies: List[float] = []
        for rec in sample_records[:50]:
            s0 = time.perf_counter()
            _ = run_batch_pricing([rec], mode=mode)
            single_latencies.append((time.perf_counter() - s0) * 1000.0)
        single_latencies.sort()
        p50 = statistics.median(single_latencies)
        p95 = single_latencies[min(len(single_latencies) - 1, int(0.95 * len(single_latencies)))]
        p99 = single_latencies[min(len(single_latencies) - 1, int(0.99 * len(single_latencies)))]

        throughput = workload_size / max(1e-6, total_ms / 1000.0)
        row = BenchmarkResult(
            run_name=f"Live API Benchmark ({workload_size} bonds)",
            workload_size=workload_size,
            engine_mode=mode,
            total_time_ms=round(total_ms, 4),
            throughput_bonds_per_sec=round(throughput, 2),
            p50_ms=round(p50, 4),
            p95_ms=round(p95, 4),
            p99_ms=round(p99, 4),
            memory_mb=round(max(rss_after - rss_before, rss_after), 2),
            environment_info=env_info,
        )
        db.add(row)
        db.flush()
        saved.append(
            BenchmarkResultResponse(
                id=row.id,
                run_name=row.run_name,
                workload_size=row.workload_size,
                engine_mode=row.engine_mode,
                total_time_ms=row.total_time_ms,
                throughput_bonds_per_sec=row.throughput_bonds_per_sec,
                p50_ms=row.p50_ms,
                p95_ms=row.p95_ms,
                p99_ms=row.p99_ms,
                memory_mb=row.memory_mb,
                environment_info=row.environment_info,
                created_at=row.created_at,
            )
        )
    db.commit()
    return saved


@router.get("/overview", response_model=OverviewStatsResponse, tags=["Overview"])
def get_overview_endpoint(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    total_bonds = int(db.scalar(select(func.count(Bond.id))) or 0)
    total_calcs = int(db.scalar(select(func.count(PricingCalculation.id))) or 0)
    succ_calcs = int(
        db.scalar(
            select(func.count(PricingCalculation.id)).where(PricingCalculation.status == "SUCCESS")
        )
        or 0
    )
    avg_latency = float(db.scalar(select(func.avg(PricingCalculation.latency_ms))) or 0.0)
    active_curves = int(db.scalar(select(func.count(YieldCurve.id))) or 0)

    # Calculate actual portfolio market value across stored portfolios (or first seeded portfolio)
    total_portfolio_val = 0.0
    first_portfolio = db.scalar(
        select(Portfolio).options(selectinload(Portfolio.holdings)).limit(1)
    )
    if first_portfolio and first_portfolio.holdings:
        for h in first_portfolio.holdings:
            b = db.get(Bond, h.bond_id)
            if b is not None:
                try:
                    dirty, _, _, _, _ = price_bond_raw(term_sheet_from_model(b), float(b.market_yield))
                    total_portfolio_val += dirty * float(h.quantity)
                except Exception:
                    pass

    recent_rows = list(
        db.scalars(
            select(PricingCalculation).order_by(desc(PricingCalculation.created_at)).limit(8)
        ).all()
    )
    recent_items = [
        CalculationHistoryItem(
            id=r.id,
            bond_id=r.bond_id,
            bond_identifier=r.bond_identifier,
            calculation_type=r.calculation_type,
            clean_price=float(r.clean_price) if r.clean_price is not None else None,
            dirty_price=float(r.dirty_price) if r.dirty_price is not None else None,
            accrued_interest=float(r.accrued_interest) if r.accrued_interest is not None else None,
            ytm=float(r.ytm) if r.ytm is not None else None,
            modified_duration=r.modified_duration,
            convexity=r.convexity,
            dv01=r.dv01,
            latency_ms=r.latency_ms,
            status=r.status,
            error_message=r.error_message,
            input_payload=r.input_payload,
            created_at=r.created_at,
        )
        for r in recent_rows
    ]

    primary_curve = db.scalar(
        select(YieldCurve)
        .options(selectinload(YieldCurve.observations))
        .where(YieldCurve.currency == "USD")
        .order_by(desc(YieldCurve.curve_date))
        .limit(1)
    )

    return OverviewStatsResponse(
        total_bonds=total_bonds,
        total_calculations=total_calcs,
        successful_calculations=succ_calcs,
        average_latency_ms=round(avg_latency, 4),
        total_portfolio_value=round(total_portfolio_val, 2),
        active_yield_curves=active_curves,
        recent_calculations=recent_items,
        primary_yield_curve=_serialize_yield_curve(primary_curve) if primary_curve else None,
    )
