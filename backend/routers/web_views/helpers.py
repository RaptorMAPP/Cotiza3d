"""
Funciones auxiliares para deserialización y parsing de formularios Web en Cotiza3D.
"""

import json
from typing import List, Dict, Any, Optional, Tuple
from backend.schemas.quote import ItemCalculationInput, HardwareCalculationInput
from backend.logger import logger


def _first_present(data: Dict[str, Any], keys: Tuple[str, ...], default: Any = "") -> Any:
    """Retorna el primer valor no vacío encontrado en el diccionario según el orden de claves."""
    for key in keys:
        val = data.get(key)
        if val is not None and val != "":
            return val
    return default


def _parse_float_value(raw_val: Any, default: float = 0.0) -> float:
    """Convierte un valor de formulario (con punto o coma decimal) a float de forma segura."""
    if raw_val is None or raw_val == "":
        return default
    try:
        return float(str(raw_val).strip().replace(",", "."))
    except (ValueError, TypeError):
        return default


def _safe_json_list(raw_json: Optional[str], field_label: str) -> List[Dict[str, Any]]:
    """Deserializa una cadena JSON esperando una lista de diccionarios."""
    if not isinstance(raw_json, str) or not raw_json.strip():
        return []
    try:
        parsed = json.loads(raw_json)
    except Exception as exc:
        logger.warning("Error al deserializar %s: %s", field_label, exc)
        return []
    if not isinstance(parsed, list):
        return []
    return [entry for entry in parsed if isinstance(entry, dict)]


def extract_order_header_from_form(form_dict: Dict[str, Any]) -> Dict[str, Any]:
    """Extrae y normaliza los campos de cabecera y modificadores globales del formulario de cotización."""
    ciudad = str(_first_present(form_dict, ("cliente_ciudad", "client_city"), "Buin")).strip()
    return {
        "cliente_nombre": str(_first_present(form_dict, ("cliente_nombre", "client_name"), "")).strip(),
        "cliente_contacto": str(_first_present(form_dict, ("cliente_contacto", "instagram_whatsapp"), "")).strip(),
        "cliente_email": str(_first_present(form_dict, ("cliente_email", "client_email"), "")).strip(),
        "cliente_ciudad": ciudad or "Buin",
        "servicio_tipo": str(_first_present(form_dict, ("servicio_tipo", "service_type_name"), "Solo impresión 3D")),
        "horas_diseno_cad": _parse_float_value(_first_present(form_dict, ("horas_diseno_cad", "cad_design_hours"), None), 0.0),
        "urgencia": str(_first_present(form_dict, ("urgencia", "urgency_name"), "Normal")),
        "metodo_entrega": str(_first_present(form_dict, ("metodo_entrega", "delivery_method_name"), "Retiro en taller (Buin)")),
        "ajuste_manual": _parse_float_value(_first_present(form_dict, ("ajuste_manual", "manual_adjustment"), None), 0.0),
        "aplica_iva": str(_first_present(form_dict, ("aplica_iva", "iva_option"), "Sin IVA")),
        "notas": str(form_dict.get("notas") or "").strip(),
    }


def _parse_hardware_json(raw_json: Optional[str]) -> List[HardwareCalculationInput]:
    """Deserializa componentes de hardware desde una cadena JSON serializada."""
    items: List[HardwareCalculationInput] = []
    for h in _safe_json_list(raw_json, "hardware_json"):
        desc = str(_first_present(h, ("nombre_insumo",), "")).strip()
        if not desc:
            continue
        items.append(HardwareCalculationInput(
            nombre_insumo=desc,
            cantidad=_first_present(h, ("cantidad",), 1),
            costo_unitario_clp=_first_present(h, ("costo_unitario_clp",), 0.0),
            aplicar_margen=bool(h.get("aplicar_margen", True))
        ))
    return items


def _list_at(values: List[Any], idx: int, default: Any) -> Any:
    """Obtiene de forma segura un elemento en la posición idx si existe y no es vacío."""
    if idx < len(values) and values[idx] not in (None, ""):
        return values[idx]
    return default


def _parse_hardware_multilist(form_multi: Any) -> List[HardwareCalculationInput]:
    """Deserializa componentes de hardware desde listas de inputs paralelos."""
    if not hasattr(form_multi, "getlist"):
        return []
    nombres = form_multi.getlist("hw_nombre")
    if not nombres:
        return []
    cantidades = form_multi.getlist("hw_cantidad")
    costos = form_multi.getlist("hw_costo")
    margenes = form_multi.getlist("hw_margen")
    items: List[HardwareCalculationInput] = []
    for i, raw_name in enumerate(nombres):
        desc = str(raw_name).strip()
        if not desc:
            continue
        raw_margin = str(_list_at(margenes, i, "true")).lower()
        items.append(HardwareCalculationInput(
            nombre_insumo=desc,
            cantidad=_list_at(cantidades, i, 1),
            costo_unitario_clp=_list_at(costos, i, 0.0),
            aplicar_margen=raw_margin in ("true", "1", "on", "yes")
        ))
    return items


def parse_hardware_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[HardwareCalculationInput]:
    """
    Parsea la lista de componentes de hardware / insumos desde los datos enviados por el navegador.
    Soporta JSON serializado (`hardware_json`) o arreglos de inputs paralelos.
    """
    items = _parse_hardware_json(form_dict.get("hardware_json"))
    return items if items else _parse_hardware_multilist(form_multi)


def _parse_items_json(raw_json: Optional[str]) -> List[ItemCalculationInput]:
    """Deserializa piezas técnicas desde una cadena JSON serializada."""
    return [
        ItemCalculationInput(
            nombre_pieza=str(_first_present(p, ("nombre_pieza",), "Pieza")),
            material=str(_first_present(p, ("material",), "PLA+")),
            gramos_por_pieza=_first_present(p, ("gramos_por_pieza",), 0.0),
            horas_impresion_por_pieza=_first_present(p, ("horas_impresion_por_pieza",), 0.0),
            cantidad=_first_present(p, ("cantidad",), 1),
            post_proceso=str(_first_present(p, ("post_proceso",), "Ninguno"))
        )
        for p in _safe_json_list(raw_json, "items_json")
    ]


def _parse_items_multilist(form_multi: Any) -> List[ItemCalculationInput]:
    """Deserializa piezas técnicas desde listas de inputs paralelos."""
    if not hasattr(form_multi, "getlist"):
        return []
    nombres = form_multi.getlist("item_nombre")
    if not nombres:
        return []
    materiales = form_multi.getlist("item_material")
    gramos = form_multi.getlist("item_gramos")
    horas = form_multi.getlist("item_horas")
    cantidades = form_multi.getlist("item_cantidad")
    posts = form_multi.getlist("item_post_proceso")
    return [
        ItemCalculationInput(
            nombre_pieza=str(_list_at(nombres, i, f"Pieza {i + 1}")),
            material=str(_list_at(materiales, i, "PLA+")),
            gramos_por_pieza=_list_at(gramos, i, 0.0),
            horas_impresion_por_pieza=_list_at(horas, i, 0.0),
            cantidad=_list_at(cantidades, i, 1),
            post_proceso=str(_list_at(posts, i, "Ninguno"))
        )
        for i in range(len(nombres))
    ]


def _parse_items_fallback(form_dict: Dict[str, Any]) -> List[ItemCalculationInput]:
    """Fallback para formularios antiguos con campos individuales de una sola pieza."""
    return [ItemCalculationInput(
        nombre_pieza=str(_first_present(form_dict, ("part_description", "nombre_pieza"), "Prototipo 3D")),
        material=str(_first_present(form_dict, ("material_name", "material"), "PLA+")),
        gramos_por_pieza=_first_present(form_dict, ("grams_per_piece", "gramos_por_pieza"), 50.0),
        horas_impresion_por_pieza=_first_present(form_dict, ("print_hours_per_piece", "horas_impresion_por_pieza"), 2.5),
        cantidad=_first_present(form_dict, ("quantity", "cantidad"), 1),
        post_proceso=str(_first_present(form_dict, ("post_process_name", "post_proceso"), "Ninguno"))
    )]


def parse_items_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[ItemCalculationInput]:
    """
    Parsea la lista de piezas técnicas desde los datos enviados por el navegador.
    Soporta JSON serializado (`items_json`), arreglos de inputs paralelos (`item_nombre`, etc.)
    y campos individuales heredados.
    """
    items = _parse_items_json(form_dict.get("items_json"))
    if not items:
        items = _parse_items_multilist(form_multi)
    if not items:
        items = _parse_items_fallback(form_dict)
    return items
