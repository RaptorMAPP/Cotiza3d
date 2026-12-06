"""
Módulo de inicialización de modelos de base de datos.
Exporta entidades de parámetros de taller y el modelo relacional de cotizaciones multi-pieza.
"""

from backend.models.parameters import (
    GeneralRates,
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod,
    QuantityDiscount
)
from backend.models.quote import (
    Cotizacion,
    CotizacionItem,
    CotizacionHardware,
    GastoCotizacion,
    Quote,
    QuoteItem,
    QuoteHardware,
    QuoteExpense
)
from backend.models.profile import UserProfile, EmpresaConfig

__all__ = [
    "GeneralRates",
    "Material",
    "ServiceType",
    "PostProcess",
    "UrgencyOption",
    "DeliveryMethod",
    "QuantityDiscount",
    "Cotizacion",
    "CotizacionItem",
    "CotizacionHardware",
    "GastoCotizacion",
    "Quote",
    "QuoteItem",
    "QuoteHardware",
    "QuoteExpense",
    "UserProfile",
    "EmpresaConfig",
]
