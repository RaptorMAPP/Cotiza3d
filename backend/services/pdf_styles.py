"""
Estilos y Paleta de Colores para la Generación de Documentos PDF en matriz3dlab.
Define la tipografía institucional, colores y formatos de celda para ReportLab.
"""

from typing import Dict, Any
from jinja2 import Undefined
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle


def format_clp(amount) -> str:
    """Formatea un monto numérico en formato CLP legible ($X.XXX).
    Maneja de forma segura valores None, Undefined de Jinja2 o no numéricos retornando $0.
    """
    if amount is None or isinstance(amount, Undefined):
        return "$0"
    try:
        return f"${int(round(float(amount))):,}".replace(",", ".")
    except (ValueError, TypeError):
        return "$0"


def get_pdf_palette() -> Dict[str, Any]:
    """Retorna la paleta de colores corporativa para los documentos PDF."""
    return {
        "primary": colors.HexColor("#0F172A"),   # Slate 900
        "brand": colors.HexColor("#2563EB"),     # Blue 600
        "accent": colors.HexColor("#0EA5E9"),    # Sky 500
        "dark": colors.HexColor("#1E293B"),      # Slate 800
        "muted": colors.HexColor("#64748B"),     # Slate 500
        "light_bg": colors.HexColor("#F8FAFC"),  # Slate 50
        "border": colors.HexColor("#CBD5E1"),    # Slate 300
    }


def get_pdf_styles(palette: Dict[str, Any]) -> Dict[str, ParagraphStyle]:
    """Retorna el conjunto de estilos de párrafo configurados para el documento formal."""
    styles = getSampleStyleSheet()

    return {
        "title": ParagraphStyle(
            "DocTitle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=palette["primary"]
        ),
        "badge": ParagraphStyle(
            "BadgeStyle",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=palette["brand"],
            alignment=2
        ),
        "section_heading": ParagraphStyle(
            "SectionHeading",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=14,
            textColor=palette["brand"],
            spaceAfter=4
        ),
        "body": ParagraphStyle(
            "Body",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=palette["dark"]
        ),
        "body_bold": ParagraphStyle(
            "BodyBold",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=palette["dark"]
        ),
        "right": ParagraphStyle(
            "Right",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=palette["dark"],
            alignment=2
        ),
        "right_bold": ParagraphStyle(
            "RightBold",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=palette["primary"],
            alignment=2
        ),
    }
