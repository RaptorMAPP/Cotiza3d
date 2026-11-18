"""
Inicializador de esquemas Pydantic.
"""

from backend.schemas.parameters import (
    GeneralRatesBase,
    GeneralRatesUpdate,
    GeneralRatesResponse,
    MaterialBase,
    MaterialCreate,
    MaterialUpdate,
    MaterialResponse,
    ServiceTypeResponse,
    PostProcessBase,
    PostProcessCreate,
    PostProcessResponse,
    UrgencyOptionBase,
    UrgencyOptionResponse,
    DeliveryMethodBase,
    DeliveryMethodCreate,
    DeliveryMethodResponse,
    QuantityDiscountResponse
)
from backend.schemas.quote import (
    QuoteCalculationInput,
    QuoteCalculationBreakdown,
    QuoteCreate,
    QuoteStatusUpdate,
    QuoteResponse,
    QuoteSummaryItem
)

__all__ = [
    "GeneralRatesBase",
    "GeneralRatesUpdate",
    "GeneralRatesResponse",
    "MaterialBase",
    "MaterialCreate",
    "MaterialUpdate",
    "MaterialResponse",
    "ServiceTypeResponse",
    "PostProcessBase",
    "PostProcessCreate",
    "PostProcessResponse",
    "UrgencyOptionBase",
    "UrgencyOptionResponse",
    "DeliveryMethodBase",
    "DeliveryMethodCreate",
    "DeliveryMethodResponse",
    "QuantityDiscountResponse",
    "QuoteCalculationInput",
    "QuoteCalculationBreakdown",
    "QuoteCreate",
    "QuoteStatusUpdate",
    "QuoteResponse",
    "QuoteSummaryItem"
]

