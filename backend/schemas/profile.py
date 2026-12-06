"""
Esquemas Pydantic v2 para validación del asistente inicial (/setup) y edición del perfil de taller.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator

SUPPORTED_CURRENCIES = ("CLP", "USD", "MXN", "EUR")
SUPPORTED_LANGUAGES = ("es", "en")


class ProfileSetupInput(BaseModel):
    """Datos requeridos en el asistente de bienvenida e instalación inicial."""

    brand_name: str = Field(default="Cotiza3D", min_length=2, max_length=150)
    admin_name: str = Field(default="Administrador", min_length=2, max_length=150)
    admin_email: str = Field(default="admin@example.com", min_length=3, max_length=150)
    password: Optional[str] = Field(default=None, max_length=128)
    require_login: bool = Field(default=False)
    currency_code: str = Field(default="CLP")
    default_language: str = Field(default="es")
    infill_factor: float = Field(default=0.35, ge=0.05, le=1.0)

    @field_validator("currency_code", mode="before")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        code = str(value or "CLP").strip().upper()
        return code if code in SUPPORTED_CURRENCIES else "CLP"

    @field_validator("default_language", mode="before")
    @classmethod
    def validate_language(cls, value: str) -> str:
        lang = str(value or "es").strip().lower()
        return lang if lang in SUPPORTED_LANGUAGES else "es"

    @field_validator("infill_factor", mode="before")
    @classmethod
    def validate_infill(cls, value) -> float:
        if value is None or value == "":
            return 0.35
        try:
            parsed = float(str(value).strip().replace(",", "."))
            return max(0.05, min(1.0, parsed))
        except (ValueError, TypeError):
            return 0.35


class ProfileUpdateInput(ProfileSetupInput):
    """Datos para actualizar el perfil de taller desde la pestaña Parámetros."""

    remove_logo: bool = Field(default=False)
