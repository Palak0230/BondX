import math
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union

from app.core.exceptions import InvalidFinancialInputError

NumericInput = Union[int, float, str, Decimal]


def to_decimal(value: NumericInput, field_name: str = "value") -> Decimal:
    """Convert numeric input to finite Decimal without silent float drift when string/Decimal passed."""
    if isinstance(value, bool):
        raise InvalidFinancialInputError(f"Invalid boolean for numeric field '{field_name}'.")
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise InvalidFinancialInputError(f"Non-finite Decimal value for '{field_name}'.")
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise InvalidFinancialInputError(f"Non-finite float value for '{field_name}'.")
        return Decimal(str(value))
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise InvalidFinancialInputError(f"Cannot parse '{field_name}' as decimal: {value}") from exc
    if not dec.is_finite():
        raise InvalidFinancialInputError(f"Non-finite value for '{field_name}'.")
    return dec


def quantize_decimal(value: Decimal, precision: int = 6) -> Decimal:
    """Round Decimal using ROUND_HALF_UP at final output boundary."""
    if precision < 0 or precision > 12:
        raise InvalidFinancialInputError(f"Output precision must be between 0 and 12, got {precision}.")
    quantum = Decimal(10) ** (-precision)
    return value.quantize(quantum, rounding=ROUND_HALF_UP)


def ensure_finite(value: float, field_name: str = "value") -> float:
    """Validate that float is finite (neither NaN nor +/-Inf)."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(float(value)):
        raise InvalidFinancialInputError(f"Non-finite numeric value for '{field_name}'.")
    return float(value)
