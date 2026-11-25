"""
Funciones auxiliares para deserialización y parsing de formularios Web en matriz3dlab.
"""

import json
from typing import List, Dict, Any
from backend.schemas.quote import ItemCalculationInput, HardwareCalculationInput
from backend.logger import logger


def parse_hardware_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[HardwareCalculationInput]:
    """
    Parsea la lista de componentes de hardware / insumos desde los datos enviados por el navegador.
    Soporta JSON serializado (`hardware_json`) o arreglos de inputs paralelos.
    """
    hw_list: List[HardwareCalculationInput] = []

    raw_json = form_dict.get("hardware_json")
    if raw_json and isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                for h in parsed:
                    desc = str(h.get("nombre_insumo") or "").strip()
                    if desc:
                        hw_list.append(HardwareCalculationInput(
                            nombre_insumo=desc,
                            cantidad=max(1, int(h.get("cantidad") or 1)),
                            costo_unitario_clp=max(0, int(round(float(h.get("costo_unitario_clp") or 0)))),
                            aplicar_margen=bool(h.get("aplicar_margen", True))
                        ))
        except Exception as exc:
            logger.warning("Error al deserializar hardware_json: %s", exc)

    if not hw_list and hasattr(form_multi, "getlist"):
        nombres = form_multi.getlist("hw_nombre")
        cantidades = form_multi.getlist("hw_cantidad")
        costos = form_multi.getlist("hw_costo")
        margenes = form_multi.getlist("hw_margen")

        if nombres:
            for i in range(len(nombres)):
                desc = nombres[i].strip() if i < len(nombres) else ""
                if desc:
                    cant = int(cantidades[i]) if i < len(cantidades) and cantidades[i] else 1
                    cost = int(float(costos[i])) if i < len(costos) and costos[i] else 0
                    mrg = (margenes[i].lower() in ("true", "1", "on", "yes")) if i < len(margenes) else True
                    hw_list.append(HardwareCalculationInput(
                        nombre_insumo=desc,
                        cantidad=max(1, cant),
                        costo_unitario_clp=max(0, cost),
                        aplicar_margen=mrg
                    ))

    return hw_list


def parse_items_from_form_data(form_dict: Dict[str, Any], form_multi: Any) -> List[ItemCalculationInput]:
    """
    Parsea la lista de piezas técnicas desde los datos enviados por el navegador.
    Soporta JSON serializado (`items_json`), arreglos de inputs paralelos (`item_nombre`, etc.)
    y campos individuales heredados.
    """
    items_list: List[ItemCalculationInput] = []

    # 1. Intentar leer desde items_json
    raw_json = form_dict.get("items_json")
    if raw_json and isinstance(raw_json, str) and raw_json.strip():
        try:
            parsed = json.loads(raw_json)
            if isinstance(parsed, list):
                for p in parsed:
                    items_list.append(ItemCalculationInput(
                        nombre_pieza=str(p.get("nombre_pieza") or "Pieza"),
                        material=str(p.get("material") or "PLA+"),
                        gramos_por_pieza=float(p.get("gramos_por_pieza") or 0.0),
                        horas_impresion_por_pieza=float(p.get("horas_impresion_por_pieza") or 0.0),
                        cantidad=int(p.get("cantidad") or 1),
                        post_proceso=str(p.get("post_proceso") or "Ninguno")
                    ))
        except Exception as exc:
            logger.warning("Error al deserializar items_json: %s", exc)

    # 2. Si no se obtuvo de items_json, intentar leer arreglos paralelos
    if not items_list and hasattr(form_multi, "getlist"):
        nombres = form_multi.getlist("item_nombre")
        materiales = form_multi.getlist("item_material")
        gramos = form_multi.getlist("item_gramos")
        horas = form_multi.getlist("item_horas")
        cantidades = form_multi.getlist("item_cantidad")
        posts = form_multi.getlist("item_post_proceso")

        if nombres:
            length = len(nombres)
            for i in range(length):
                items_list.append(ItemCalculationInput(
                    nombre_pieza=nombres[i] if i < len(nombres) and nombres[i] else f"Pieza {i+1}",
                    material=materiales[i] if i < len(materiales) else "PLA+",
                    gramos_por_pieza=float(gramos[i]) if i < len(gramos) and gramos[i] else 0.0,
                    horas_impresion_por_pieza=float(horas[i]) if i < len(horas) and horas[i] else 0.0,
                    cantidad=int(cantidades[i]) if i < len(cantidades) and cantidades[i] else 1,
                    post_proceso=posts[i] if i < len(posts) else "Ninguno"
                ))

    # 3. Fallback: Campos individuales
    if not items_list:
        nombre = form_dict.get("part_description") or form_dict.get("nombre_pieza") or "Prototipo 3D"
        material = form_dict.get("material_name") or form_dict.get("material") or "PLA+"
        try:
            gramos = float(form_dict.get("grams_per_piece") or form_dict.get("gramos_por_pieza") or 50.0)
        except ValueError:
            gramos = 50.0
        try:
            horas = float(form_dict.get("print_hours_per_piece") or form_dict.get("horas_impresion_por_pieza") or 2.5)
        except ValueError:
            horas = 2.5
        try:
            cantidad = int(form_dict.get("quantity") or form_dict.get("cantidad") or 1)
        except ValueError:
            cantidad = 1
        post = form_dict.get("post_process_name") or form_dict.get("post_proceso") or "Ninguno"

        items_list.append(ItemCalculationInput(
            nombre_pieza=nombre,
            material=material,
            gramos_por_pieza=gramos,
            horas_impresion_por_pieza=horas,
            cantidad=cantidad,
            post_proceso=post
        ))

    return items_list
