"""
Configuración de plantillas Jinja2 y filtros globales para la capa Web de matriz3dlab.
"""

from pathlib import Path
from datetime import timedelta
from fastapi.templating import Jinja2Templates
from backend.services.pdf_styles import format_clp

templates_path = Path(__file__).resolve().parent.parent.parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_path))

# Registrar filtro personalizado de formateo de moneda CLP y utilidades en Jinja2
templates.env.filters["format_clp"] = format_clp
templates.env.globals["timedelta"] = timedelta
