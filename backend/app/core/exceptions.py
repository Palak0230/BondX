from typing import Any, Dict, Optional


class BondXError(Exception):
    """Base domain exception for BondX."""

    status_code: int = 400
    error_code: str = "BONDX_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class InvalidFinancialInputError(BondXError):
    status_code = 422
    error_code = "INVALID_FINANCIAL_INPUT"


class DayCountError(BondXError):
    status_code = 422
    error_code = "DAY_COUNT_ERROR"


class ScheduleGenerationError(BondXError):
    status_code = 422
    error_code = "SCHEDULE_GENERATION_ERROR"


class ConvergenceError(BondXError):
    status_code = 422
    error_code = "SOLVER_NON_CONVERGENCE"


class EntityNotFoundError(BondXError):
    status_code = 404
    error_code = "ENTITY_NOT_FOUND"


class MarketDataError(BondXError):
    status_code = 404
    error_code = "MARKET_DATA_ERROR"
