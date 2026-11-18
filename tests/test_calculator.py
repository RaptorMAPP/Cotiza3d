"""
Pruebas unitarias para el motor de cálculo exacto QuotingEngine en matriz3dlab.
Verifica las fórmulas a nivel de ítem individual (line-item) y consolidado multi-pieza (order-level) en CLP.
"""

import pytest
from backend.models.parameters import (
    GeneralRates,
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod
)
from backend.schemas.quote import (
    ItemCalculationInput,
    OrderCalculationInput
)
from backend.services.calculator import QuotingEngine


@pytest.fixture
def sample_rates():
    return GeneralRates(
        tarifa_hora_maquina=1000.0,
        tarifa_hora_cad=6000.0,
        margen_produccion=30.0,
        merma_material=10.0,
        costo_fijo_pedido=0.0,
        margen_minimo_aceptable=15.0,
        tasa_iva=19.0,
        dias_validez_cotizacion=7,
        folio_actual=1001
    )


@pytest.fixture
def sample_material():
    return Material(
        name="PETG-CF / fibra de carbono",
        cost_per_kg=35000.0,
        difficulty_factor=1.20
    )


@pytest.fixture
def sample_service():
    return ServiceType(
        name="Diseño CAD + impresión 3D",
        includes_printing=True,
        includes_design=True
    )


@pytest.fixture
def sample_post_process():
    return PostProcess(
        name="Lijado básico",
        cost_per_piece=1500.0
    )


@pytest.fixture
def sample_urgency():
    return UrgencyOption(
        name="Urgente",
        surcharge_percent=30.0,
        estimated_turnaround="Por confirmar (evaluación express)"
    )


@pytest.fixture
def sample_delivery():
    return DeliveryMethod(
        name="Envío por pagar (Starken / Chilexpress / Blue Express)",
        packaging_cost=1500.0
    )


def test_quantity_discount_scales():
    """Valida la escala de descuentos por volumen."""
    assert QuotingEngine.get_quantity_discount_percent(1) == 0.0
    assert QuotingEngine.get_quantity_discount_percent(4) == 0.0
    assert QuotingEngine.get_quantity_discount_percent(5) == 5.0
    assert QuotingEngine.get_quantity_discount_percent(9) == 5.0
    assert QuotingEngine.get_quantity_discount_percent(10) == 10.0
    assert QuotingEngine.get_quantity_discount_percent(24) == 10.0
    assert QuotingEngine.get_quantity_discount_percent(25) == 15.0
    assert QuotingEngine.get_quantity_discount_percent(49) == 15.0
    assert QuotingEngine.get_quantity_discount_percent(50) == 20.0
    assert QuotingEngine.get_quantity_discount_percent(100) == 20.0


def test_single_item_exact_formulas(
    sample_rates,
    sample_material,
    sample_service,
    sample_post_process
):
    """
    Prueba paso a paso de las fórmulas a nivel de ítem:
    1. Material: (100g / 1000 * 35000 * 1.10) * 1.20 = 3850 * 1.20 = 4620 CLP
    2. Máquina: 3.0h * 1000 = 3000 CLP
    3. Costo Producción Base: 4620 + 3000 = 7620 CLP
    4. Precio Impresión Base (+30% margen): 7620 * 1.30 = 9906 CLP
    5. Descuento Cantidad (10 unidades -> 10%):
       Total bruto impresión: 9906 * 10 = 99060 CLP
       Descuento (10%): 9906 CLP
       Subtotal neto impresión: 99060 - 9906 = 89154 CLP
    6. Post-Proceso: 1500 * 10 = 15000 CLP
    7. Subtotal Pieza Neto: 89154 + 15000 = 104154 CLP
    """
    item_in = ItemCalculationInput(
        nombre_pieza="Engranaje reforzado CF",
        material="PETG-CF / fibra de carbono",
        gramos_por_pieza=100.0,
        horas_impresion_por_pieza=3.0,
        cantidad=10,
        post_proceso="Lijado básico"
    )

    res = QuotingEngine.compute_item(
        item=item_in,
        rates=sample_rates,
        material=sample_material,
        post_proc=sample_post_process,
        service=sample_service
    )

    assert res.costo_material_unitario == 4620
    assert res.costo_maquina_unitario == 3000
    assert res.costo_produccion_unitario == 7620
    assert res.precio_impresion_unitario_base == 9906
    assert res.cantidad == 10
    assert res.descuento_porcentaje == 10.0
    assert res.descuento_monto == 9906
    assert res.precio_impresion_neto_total == 89154
    assert res.costo_post_proceso_total == 15000
    assert res.subtotal_pieza_neto == 104154
    assert res.peso_subtotal_gramos == 1000.0
    assert res.tiempo_subtotal_horas == 30.0


def test_multi_item_order_aggregation(
    sample_rates,
    sample_material,
    sample_service,
    sample_post_process,
    sample_urgency,
    sample_delivery
):
    """
    Verifica consolidación multi-pieza de orden:
    Pieza 1 (10 un. PETG-CF): Subtotal = 104154 CLP
    Pieza 2 (2 un. PLA+ estándar):
       Gramos: 50g, Horas: 2h. Material: 15000/kg (PLA+) -> 50/1000 * 15000 * 1.10 = 825
       Máquina: 2h * 1000 = 2000
       Producción: 825 + 2000 = 2825
       Base (+30%): 2825 * 1.30 = 3672.5 -> 3673 CLP
       Cantidad 2 (0% desc): 3673 * 2 = 7346 CLP
       Post-proceso Ninguno = 0
       Subtotal Pieza 2: 7346 CLP
    Subtotal Piezas: 104154 + 7346 = 111500 CLP
    CAD (2.0h * 6000): 12000 CLP
    Subtotal Operacional: 111500 + 12000 = 123500 CLP
    Urgencia (+30%): 123500 * 0.30 = 37050 CLP
    Embalaje: 1500 CLP
    Ajuste manual: 0
    Total Neto: 123500 + 37050 + 1500 = 162050 CLP
    IVA (+19%): 162050 * 0.19 = 30789.5 -> 30790 CLP
    Total Final: 162050 + 30790 = 192840 CLP
    """
    mat_pla = Material(name="PLA+", cost_per_kg=15000.0, difficulty_factor=1.0)
    post_none = PostProcess(name="Ninguno", cost_per_piece=0.0)

    materials_map = {
        sample_material.name: sample_material,
        mat_pla.name: mat_pla
    }
    posts_map = {
        sample_post_process.name: sample_post_process,
        post_none.name: post_none
    }

    order_in = OrderCalculationInput(
        cliente_nombre="Empresa Industrial SpA",
        servicio_tipo="Diseño CAD + impresión 3D",
        horas_diseno_cad=2.0,
        urgencia="Urgente",
        metodo_entrega="Envío por pagar (Starken / Chilexpress / Blue Express)",
        ajuste_manual=0.0,
        aplica_iva="Con IVA",
        items=[
            ItemCalculationInput(
                nombre_pieza="Engranaje reforzado CF",
                material="PETG-CF / fibra de carbono",
                gramos_por_pieza=100.0,
                horas_impresion_por_pieza=3.0,
                cantidad=10,
                post_proceso="Lijado básico"
            ),
            ItemCalculationInput(
                nombre_pieza="Tapa lateral protectora",
                material="PLA+",
                gramos_por_pieza=50.0,
                horas_impresion_por_pieza=2.0,
                cantidad=2,
                post_proceso="Ninguno"
            )
        ]
    )

    res = QuotingEngine.compute_order(
        order=order_in,
        rates=sample_rates,
        service=sample_service,
        urgency=sample_urgency,
        delivery=sample_delivery,
        materials_map=materials_map,
        post_procs_map=posts_map
    )

    assert len(res.items) == 2
    assert res.total_piezas_unidades == 12  # 10 + 2
    assert res.peso_total_gramos == 1100.0  # 1000g + 100g
    assert res.tiempo_total_horas == 34.0   # 30h + 4h
    assert res.subtotal_piezas_neto == 111498
    assert res.subtotal_cad_neto == 12000
    assert res.subtotal_operacional == 123498
    assert res.recargo_urgencia_clp == 37049
    assert res.embalaje_clp == 1500
    assert res.total_neto == 162047
    assert res.iva_clp == 30789
    assert res.total_final == 192836


def test_service_without_printing(sample_rates, sample_material, sample_delivery):
    """Verifica que si el servicio es 'Solo diseño 3D', material y máquina sean 0."""
    service_only_cad = ServiceType(
        name="Solo diseño 3D / digitalización CAD",
        includes_printing=False,
        includes_design=True
    )
    post_none = PostProcess(name="Ninguno", cost_per_piece=0.0)
    urg_normal = UrgencyOption(name="Normal", surcharge_percent=0.0, estimated_turnaround="3 a 5 días hábiles")

    materials_map = {sample_material.name: sample_material}
    posts_map = {post_none.name: post_none}

    order_in = OrderCalculationInput(
        servicio_tipo="Solo diseño 3D / digitalización CAD",
        horas_diseno_cad=3.0,
        urgencia="Normal",
        metodo_entrega="Retiro en taller (Buin)",
        ajuste_manual=0.0,
        aplica_iva="Sin IVA",
        items=[
            ItemCalculationInput(
                nombre_pieza="Modelado paramétrico",
                material=sample_material.name,
                gramos_por_pieza=100.0,
                horas_impresion_por_pieza=5.0,
                cantidad=1,
                post_proceso="Ninguno"
            )
        ]
    )

    res = QuotingEngine.compute_order(
        order=order_in,
        rates=sample_rates,
        service=service_only_cad,
        urgency=urg_normal,
        delivery=sample_delivery,
        materials_map=materials_map,
        post_procs_map=posts_map
    )

    assert res.items[0].costo_material_unitario == 0
    assert res.items[0].costo_maquina_unitario == 0
    assert res.subtotal_piezas_neto == 0
    assert res.subtotal_cad_neto == 18000  # 3.0h * 6000
    assert res.net_total == 19500         # 18000 CAD + 1500 packaging
    assert res.iva_clp == 0
    assert res.total_final == 19500
