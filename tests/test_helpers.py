"""
Pruebas unitarias de comportamiento para funciones de deserialización en web_views/helpers.py.
Verifica la robustez de parsing ante JSON serializado, listas paralelas de formulario,
fallbacks planos y entradas malformadas o corruptas sin lanzar excepciones no controladas.
"""

import pytest
from backend.routers.web_views.helpers import (
    parse_hardware_from_form_data,
    parse_items_from_form_data
)


class DummyMultiDict:
    """Simulador mínimo de FormData multidict con soporte para getlist()."""
    def __init__(self, data=None):
        self._data = data or {}

    def getlist(self, key):
        return self._data.get(key, [])


def test_parse_hardware_from_valid_json():
    """Verifica que hardware_json válido retorne objetos HardwareCalculationInput correctos."""
    raw = '[{"nombre_insumo": "Inserto M3", "cantidad": 4, "costo_unitario_clp": 150, "aplicar_margen": true}]'
    form_dict = {"hardware_json": raw}
    result = parse_hardware_from_form_data(form_dict, DummyMultiDict())

    assert len(result) == 1
    assert result[0].nombre_insumo == "Inserto M3"
    assert result[0].cantidad == 4
    assert result[0].costo_unitario_clp == 150
    assert result[0].aplicar_margen is True


def test_parse_hardware_from_malformed_json_fallback():
    """Verifica que un JSON truncado o corrupto no lance excepción y use el fallback."""
    form_dict = {"hardware_json": "{ esto no es un json valido }"}
    multi = DummyMultiDict({
        "hw_nombre": ["Perno M4x20"],
        "hw_cantidad": ["2"],
        "hw_costo": ["300"],
        "hw_margen": ["true"]
    })
    result = parse_hardware_from_form_data(form_dict, multi)

    assert len(result) == 1
    assert result[0].nombre_insumo == "Perno M4x20"
    assert result[0].cantidad == 2
    assert result[0].costo_unitario_clp == 300


def test_parse_items_from_valid_json():
    """Verifica que items_json válido retorne instancias de ItemCalculationInput completas."""
    raw = '[{"nombre_pieza": "Carcasa Frontal", "material": "PETG", "gramos_por_pieza": 45.5, "horas_impresion_por_pieza": 3.2, "cantidad": 2, "post_proceso": "Lijado básico"}]'
    form_dict = {"items_json": raw}
    result = parse_items_from_form_data(form_dict, DummyMultiDict())

    assert len(result) == 1
    item = result[0]
    assert item.nombre_pieza == "Carcasa Frontal"
    assert item.material == "PETG"
    assert item.gramos_por_pieza == 45.5
    assert item.horas_impresion_por_pieza == 3.2
    assert item.cantidad == 2
    assert item.post_proceso == "Lijado básico"


def test_parse_items_from_multilist():
    """Verifica el parseo desde listas de inputs paralelos generados por HTMX."""
    form_dict = {}
    multi = DummyMultiDict({
        "item_nombre": ["Soporte Izquierdo", "Soporte Derecho"],
        "item_material": ["PLA+", "PLA+"],
        "item_gramos": ["20.0", "22.5"],
        "item_horas": ["1.5", "1.8"],
        "item_cantidad": ["1", "1"],
        "item_post_proceso": ["Ninguno", "Ninguno"]
    })
    result = parse_items_from_form_data(form_dict, multi)

    assert len(result) == 2
    assert result[0].nombre_pieza == "Soporte Izquierdo"
    assert result[1].nombre_pieza == "Soporte Derecho"


def test_parse_items_fallback_single():
    """Verifica el fallback a formulario heredado de pieza única cuando no hay JSON ni multi-inputs."""
    form_dict = {
        "part_description": "Engranaje Helicoidal",
        "material_name": "Nylon",
        "grams_per_piece": "15.0",
        "print_hours_per_piece": "1.0",
        "quantity": "5",
        "post_process_name": "Ninguno"
    }
    result = parse_items_from_form_data(form_dict, DummyMultiDict())

    assert len(result) == 1
    assert result[0].nombre_pieza == "Engranaje Helicoidal"
    assert result[0].material == "Nylon"
    assert result[0].cantidad == 5
