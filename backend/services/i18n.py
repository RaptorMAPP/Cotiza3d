"""
Servicio de Internacionalización Bilingüe (ES / EN) y Formateo Monetario para Cotiza3D.
Carga diccionarios desacoplados desde ./locales/es.json y ./locales/en.json.
"""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

from backend.logger import logger
from backend.services.pdf_styles import format_clp

LOCALES_DIR = Path(__file__).resolve().parent.parent.parent / "locales"
SUPPORTED_LANGS = ("es", "en")

CURRENCY_SYMBOLS: Dict[str, str] = {
    "CLP": "$",
    "USD": "US$",
    "MXN": "MX$",
    "EUR": "€",
}


@lru_cache(maxsize=4)
def _load_locale_file(lang: str) -> Dict[str, str]:
    """Carga en memoria el diccionario JSON de un idioma soportado."""
    safe_lang = lang if lang in SUPPORTED_LANGS else "es"
    file_path = LOCALES_DIR / f"{safe_lang}.json"
    if not file_path.is_file():
        logger.warning("Archivo de idioma no encontrado: %s", file_path)
        return {}
    try:
        return json.loads(file_path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.error("Error al leer diccionario i18n %s: %s", file_path, exc)
        return {}


class I18nService:
    """Provee traducción de etiquetas UI, estados comerciales y documentos PDF."""

    @staticmethod
    def normalize_lang(raw_lang: Optional[str], fallback: str = "es") -> str:
        """Normaliza un código de idioma garantizando 'es' o 'en'."""
        if not raw_lang:
            return fallback if fallback in SUPPORTED_LANGS else "es"
        cleaned = str(raw_lang).strip().lower()[:2]
        return cleaned if cleaned in SUPPORTED_LANGS else (fallback if fallback in SUPPORTED_LANGS else "es")

    @classmethod
    def resolve_lang(cls, request: Optional[Any], fallback: str = "es") -> str:
        """Resuelve el idioma activo desde query param, cookie de sesión o perfil del taller."""
        if request is None:
            return cls.normalize_lang(fallback)
        query_lang = request.query_params.get("lang") if hasattr(request, "query_params") else None
        if query_lang:
            return cls.normalize_lang(query_lang, fallback)
        cookie_lang = request.cookies.get("app_lang") if hasattr(request, "cookies") else None
        return cls.normalize_lang(cookie_lang, fallback)

    @classmethod
    def translate(cls, key: str, lang: str = "es") -> str:
        """Traduce una clave usando el diccionario del idioma solicitado con fallback a español."""
        active_lang = cls.normalize_lang(lang)
        primary = _load_locale_file(active_lang)
        if key in primary:
            return primary[key]
        fallback_dict = _load_locale_file("es")
        return fallback_dict.get(key, key)

    @classmethod
    def translate_status(cls, status_value: str, lang: str = "es") -> str:
        """Traduce un estado del flujo comercial preservando el identificador interno de BD."""
        clean_status = str(status_value or "").strip()
        key = f"status.{clean_status}"
        translated = cls.translate(key, lang)
        return clean_status if translated == key else translated

    @staticmethod
    def get_all_dictionaries() -> Dict[str, Dict[str, str]]:
        """Retorna ambos diccionarios (es y en) para hidratación instantánea en el cliente."""
        return {
            "es": _load_locale_file("es"),
            "en": _load_locale_file("en"),
        }

    @staticmethod
    def format_money(amount: Any, currency_code: str = "CLP") -> str:
        """Formatea montos monetarios respetando el estándar entero CLP o prefijo internacional."""
        code = str(currency_code or "CLP").upper()
        base_formatted = format_clp(amount)
        if code == "CLP":
            return base_formatted
        symbol = CURRENCY_SYMBOLS.get(code, "$")
        return base_formatted.replace("$", symbol, 1)
