import csv
import hashlib
import io
import json
import time
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.analytics.risk import compute_risk_metrics
from app.core.config import get_settings
from app.core.exceptions import InvalidFinancialInputError
from app.engine.pricer import price_bond
from app.engine.vectorized_pricer import price_batch_optimized, price_batch_reference
from app.engine.ytm_solver import solve_ytm
from app.models.calculation import PricingCalculation
from app.schemas.bond import CashFlowResponse
from app.schemas.pricing import (
    BatchPricingItemOutput,
    BatchPricingResponse,
    PriceCalculationRequest,
    PriceCalculationResponse,
    YTMRequest,
    YTMResponse,
)
from app.services.bond_service import get_bond_or_404, term_sheet_from_input, term_sheet_from_model


def _canonical_hash(payload: Dict[str, Any]) -> str:
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def calculate_price_and_record(db: Session, req: PriceCalculationRequest) -> PriceCalculationResponse:
    t0 = time.perf_counter()
    bond = get_bond_or_404(db, req.bond_id) if req.bond_id is not None else None

    if bond is not None:
        ts = term_sheet_from_model(bond)
        y = float(req.market_yield) if req.market_yield is not None else float(bond.market_yield)
        bond_identifier = bond.isin
    else:
        assert req.term_sheet is not None
        ts = term_sheet_from_input(req.term_sheet)
        assert req.market_yield is not None
        y = float(req.market_yield)
        bond_identifier = "INLINE-TERM-SHEET"

    payload_dict = req.model_dump(mode="json")
    req_hash = _canonical_hash(payload_dict)

    try:
        valuation = price_bond(
            ts,
            y,
            output_precision=req.output_precision,
            compounding_frequency=req.compounding_frequency,
        )
        risk = compute_risk_metrics(
            ts,
            y,
            compounding_frequency=req.compounding_frequency,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        calc_id: Optional[int] = None
        if req.persist_history:
            record = PricingCalculation(
                bond_id=bond.id if bond else None,
                bond_identifier=bond_identifier,
                request_hash=req_hash,
                input_payload=payload_dict,
                clean_price=valuation.clean_price,
                dirty_price=valuation.dirty_price,
                accrued_interest=valuation.accrued_interest,
                ytm=Decimal(str(round(y, 8))),
                macaulay_duration=risk.macaulay_duration,
                modified_duration=risk.modified_duration,
                dollar_duration=risk.dollar_duration,
                dv01=risk.dv01,
                convexity=risk.convexity,
                latency_ms=latency_ms,
                status="SUCCESS",
                calculation_type="PRICE",
            )
            db.add(record)
            if bond is not None and req.market_yield is None:
                bond.last_clean_price = valuation.clean_price
                bond.last_dirty_price = valuation.dirty_price
            db.commit()
            db.refresh(record)
            calc_id = record.id

        cf_outputs = [
            CashFlowResponse(
                period_index=cf.period_index,
                payment_date=cf.payment_date,
                accrual_start_date=cf.accrual_start_date,
                accrual_end_date=cf.accrual_end_date,
                accrual_fraction=cf.accrual_fraction,
                period_number_t=cf.period_number_t,
                coupon_amount=cf.coupon_amount,
                principal_repayment=cf.principal_repayment,
                total_cash_flow=cf.total_cash_flow,
                discount_factor=cf.discount_factor,
                present_value=cf.present_value,
                remaining_principal=cf.remaining_principal,
                is_stub=cf.is_stub,
            )
            for cf in valuation.cashflows
        ]

        return PriceCalculationResponse(
            calculation_id=calc_id,
            bond_id=bond.id if bond else None,
            clean_price=valuation.clean_price,
            dirty_price=valuation.dirty_price,
            accrued_interest=valuation.accrued_interest,
            market_yield=valuation.market_yield,
            ytm=valuation.market_yield,
            face_value=ts.face_value,
            coupon_rate=ts.coupon_rate,
            compounding_frequency=valuation.compounding_frequency,
            valuation_status=valuation.valuation_status,
            macaulay_duration=risk.macaulay_duration,
            modified_duration=risk.modified_duration,
            dollar_duration=risk.dollar_duration,
            dv01=risk.dv01,
            convexity=risk.convexity,
            latency_ms=latency_ms,
            cashflows=cf_outputs,
            explanation=valuation.explanation,
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        if req.persist_history:
            failed_rec = PricingCalculation(
                bond_id=bond.id if bond else None,
                bond_identifier=bond_identifier,
                request_hash=req_hash,
                input_payload=payload_dict,
                latency_ms=latency_ms,
                status="FAILED",
                error_message=str(exc),
                calculation_type="PRICE",
            )
            db.add(failed_rec)
            db.commit()
        raise


def calculate_ytm_and_record(db: Session, req: YTMRequest) -> YTMResponse:
    t0 = time.perf_counter()
    bond = get_bond_or_404(db, req.bond_id) if req.bond_id is not None else None
    ts = term_sheet_from_model(bond) if bond is not None else term_sheet_from_input(req.term_sheet)  # type: ignore[arg-type]

    payload_dict = req.model_dump(mode="json")
    req_hash = _canonical_hash(payload_dict)

    try:
        res = solve_ytm(
            ts,
            req.target_price,
            price_type=req.price_type,
            compounding_frequency=req.compounding_frequency,
            tolerance=req.tolerance,
            max_iterations=req.max_iterations,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0

        rec = PricingCalculation(
            bond_id=bond.id if bond else None,
            bond_identifier=bond.isin if bond else "INLINE-YTM",
            request_hash=req_hash,
            input_payload=payload_dict,
            clean_price=Decimal(str(round(res.solved_clean_price, 6))),
            dirty_price=Decimal(str(round(res.solved_dirty_price, 6))),
            ytm=Decimal(str(round(res.ytm, 8))),
            solver_iterations=res.iterations,
            solver_converged=res.converged,
            pricing_residual=res.pricing_residual,
            latency_ms=latency_ms,
            status="SUCCESS",
            calculation_type="YTM_SOLVE",
        )
        db.add(rec)
        db.commit()

        return YTMResponse(
            ytm=res.ytm,
            iterations=res.iterations,
            converged=res.converged,
            pricing_residual=res.pricing_residual,
            method=res.method,
            target_price=res.target_price,
            price_type=res.price_type,
            solved_dirty_price=res.solved_dirty_price,
            solved_clean_price=res.solved_clean_price,
            latency_ms=latency_ms,
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - t0) * 1000.0
        db.add(
            PricingCalculation(
                bond_id=bond.id if bond else None,
                bond_identifier=bond.isin if bond else "INLINE-YTM",
                request_hash=req_hash,
                input_payload=payload_dict,
                solver_converged=False,
                latency_ms=latency_ms,
                status="FAILED",
                error_message=str(exc),
                calculation_type="YTM_SOLVE",
            )
        )
        db.commit()
        raise


def run_batch_pricing(
    records: List[Dict[str, Any]],
    *,
    mode: str = "optimized",
    output_precision: int = 6,
) -> BatchPricingResponse:
    t0 = time.perf_counter()
    if mode == "reference":
        raw_results = price_batch_reference(records, output_precision=output_precision)
    else:
        raw_results = price_batch_optimized(records, output_precision=output_precision)
    elapsed_ms = max(0.001, (time.perf_counter() - t0) * 1000.0)

    succeeded = sum(1 for r in raw_results if r.status == "SUCCESS")
    failed = len(raw_results) - succeeded
    throughput = (len(raw_results) / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    return BatchPricingResponse(
        total_records=len(raw_results),
        valid_records=succeeded,
        invalid_records=failed,
        successfully_priced=succeeded,
        failed_calculations=failed,
        processing_duration_ms=round(elapsed_ms, 4),
        throughput_bonds_per_sec=round(throughput, 2),
        engine_mode=mode,
        results=[
            BatchPricingItemOutput(
                index=r.index,
                identifier=r.identifier,
                status=r.status,
                clean_price=r.clean_price,
                dirty_price=r.dirty_price,
                accrued_interest=r.accrued_interest,
                market_yield=r.market_yield,
                error_message=r.error_message,
            )
            for r in raw_results
        ],
    )


def parse_csv_bytes_to_records(content: bytes) -> List[Dict[str, Any]]:
    settings = get_settings()
    if len(content) > settings.max_csv_upload_bytes:
        raise InvalidFinancialInputError(
            f"CSV file exceeds maximum allowed size of {settings.max_csv_upload_bytes} bytes."
        )
    if not content.strip():
        raise InvalidFinancialInputError("Uploaded CSV file is empty.")

    try:
        text_data = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InvalidFinancialInputError("CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text_data))
    if not reader.fieldnames:
        raise InvalidFinancialInputError("CSV file is missing a header row.")

    records: List[Dict[str, Any]] = []
    for row in reader:
        if len(records) >= settings.max_csv_rows:
            raise InvalidFinancialInputError(
                f"CSV exceeds maximum allowed row limit ({settings.max_csv_rows})."
            )
        cleaned = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k is not None}
        if any(str(v).strip() for v in cleaned.values() if v is not None):
            records.append(cleaned)

    if not records:
        raise InvalidFinancialInputError("CSV contains no data rows.")
    return records
