"""
Motor de Cálculo Matemático para Cotizaciones Multi-Pieza en Cotiza3D.
Implementa el cálculo analítico a nivel de cada ítem (line-item) y la agregación consolidada
del pedido (Order level) con redondeo limpio a CLP enteros y preservación de todas las fórmulas de taller.
"""

from typing import Dict, List, Optional, Tuple
from backend.models.parameters import (
    GeneralRates,
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod,
    QuantityDiscount
)
from backend.schemas.quote import (
    ItemCalculationInput,
    ItemCalculationBreakdown,
    HardwareCalculationInput,
    HardwareCalculationBreakdown,
    OrderCalculationInput,
    OrderCalculationBreakdown
)

DEFAULT_DISCOUNT_TIERS: Tuple[Tuple[int, float], ...] = (
    (50, 20.0),
    (25, 15.0),
    (10, 10.0),
    (5, 5.0),
)


class QuotingEngine:
    """Calculadora técnica y financiera para piezas individuales y órdenes multi-pieza."""

    @staticmethod
    def _matches_discount_tier(quantity: int, tier: QuantityDiscount) -> bool:
        """Evalúa si la cantidad solicitada pertenece al tramo de descuento configurado."""
        if tier.max_units is not None:
            return tier.min_units <= quantity <= tier.max_units
        return quantity >= tier.min_units

    @classmethod
    def get_quantity_discount_percent(cls, quantity: int, discounts: Optional[List[QuantityDiscount]] = None) -> float:
        """
        Determina el porcentaje de descuento por volumen según el catálogo o la escala oficial:
        1-4: 0%, 5-9: 5%, 10-24: 10%, 25-49: 15%, 50+: 20%.
        """
        if discounts:
            for tier in discounts:
                if cls._matches_discount_tier(quantity, tier):
                    return float(tier.discount_percent)

        for min_qty, pct in DEFAULT_DISCOUNT_TIERS:
            if quantity >= min_qty:
                return pct
        return 0.0

    @staticmethod
    def _compute_production_costs(
        item: ItemCalculationInput,
        rates: GeneralRates,
        material: Material,
        includes_printing: bool
    ) -> Tuple[int, int, int, int]:
        """Calcula costos unitarios de material, máquina, producción base y precio unitario con margen."""
        if includes_printing:
            merma_factor = 1.0 + (rates.merma_material / 100.0)
            base_material = (item.gramos_por_pieza / 1000.0) * material.cost_per_kg * merma_factor
            unit_material_cost = int(round(base_material * material.difficulty_factor))
            unit_machine_cost = int(round(item.horas_impresion_por_pieza * rates.tarifa_hora_maquina))
        else:
            unit_material_cost = 0
            unit_machine_cost = 0

        unit_production_cost = unit_material_cost + unit_machine_cost
        margen_factor = 1.0 + (rates.margen_produccion / 100.0)
        unit_base_print_price = int(round(unit_production_cost * margen_factor))
        return unit_material_cost, unit_machine_cost, unit_production_cost, unit_base_print_price

    @classmethod
    def _apply_discounts_and_postproc(
        cls,
        qty: int,
        unit_base_print_price: int,
        post_proc: PostProcess,
        discounts: Optional[List[QuantityDiscount]]
    ) -> Tuple[float, int, int, int, int]:
        """Aplica descuentos por escala de cantidad y suma el costo total de post-proceso."""
        descuento_porcentaje = cls.get_quantity_discount_percent(qty, discounts)
        subtotal_impresion_bruto = unit_base_print_price * qty
        descuento_monto = int(round(subtotal_impresion_bruto * (descuento_porcentaje / 100.0)))
        precio_impresion_neto_total = subtotal_impresion_bruto - descuento_monto
        costo_post_proceso_total = int(round(post_proc.cost_per_piece * qty))
        subtotal_pieza_neto = precio_impresion_neto_total + costo_post_proceso_total
        return (
            descuento_porcentaje,
            descuento_monto,
            precio_impresion_neto_total,
            costo_post_proceso_total,
            subtotal_pieza_neto,
        )

    @classmethod
    def compute_item(
        cls,
        item: ItemCalculationInput,
        rates: GeneralRates,
        material: Material,
        post_proc: PostProcess,
        service: ServiceType,
        discounts: Optional[List[QuantityDiscount]] = None
    ) -> ItemCalculationBreakdown:
        """Calcula las variables financieras y técnicas consolidadas de una pieza individual."""
        qty = max(1, item.cantidad)
        unit_mat, unit_mach, unit_prod, unit_base_price = cls._compute_production_costs(
            item, rates, material, service.includes_printing
        )
        disc_pct, disc_amt, net_print, post_total, item_net = cls._apply_discounts_and_postproc(
            qty, unit_base_price, post_proc, discounts
        )

        return ItemCalculationBreakdown(
            nombre_pieza=item.nombre_pieza or "Pieza sin nombre",
            material=material.name,
            material_cost_per_kg=material.cost_per_kg,
            material_difficulty_factor=material.difficulty_factor,
            gramos_por_pieza=item.gramos_por_pieza,
            horas_impresion_por_pieza=item.horas_impresion_por_pieza,
            cantidad=qty,
            post_proceso=post_proc.name,
            tarifa_post_proceso=post_proc.cost_per_piece,
            costo_material_unitario=unit_mat,
            costo_maquina_unitario=unit_mach,
            costo_produccion_unitario=unit_prod,
            precio_impresion_unitario_base=unit_base_price,
            descuento_porcentaje=disc_pct,
            descuento_monto=disc_amt,
            precio_impresion_neto_total=net_print,
            costo_post_proceso_total=post_total,
            subtotal_pieza_neto=item_net,
            peso_subtotal_gramos=round(item.gramos_por_pieza * qty, 2),
            tiempo_subtotal_horas=round(item.horas_impresion_por_pieza * qty, 2),
        )

    @classmethod
    def compute_hardware_item(
        cls,
        hw: HardwareCalculationInput,
        rates: GeneralRates
    ) -> HardwareCalculationBreakdown:
        """
        Calcula el precio de venta unitario y subtotal para un insumo o componente de hardware:
        - Si aplicar_margen es True: precio_unitario = costo_unitario * (1 + margen_produccion %)
        - Si aplicar_margen es False: precio_unitario = costo_unitario (pasa directo sin recargo)
        """
        qty = max(1, hw.cantidad)
        unit_cost = max(0, int(round(hw.costo_unitario_clp)))

        if hw.aplicar_margen:
            margen_factor = 1.0 + (rates.margen_produccion / 100.0)
            unit_sale_price = int(round(unit_cost * margen_factor))
        else:
            unit_sale_price = unit_cost

        return HardwareCalculationBreakdown(
            nombre_insumo=hw.nombre_insumo.strip() or "Insumo / Hardware",
            cantidad=qty,
            costo_unitario_clp=unit_cost,
            aplicar_margen=hw.aplicar_margen,
            precio_unitario_venta_clp=unit_sale_price,
            subtotal_neto_clp=unit_sale_price * qty
        )

    @staticmethod
    def _resolve_item_catalogs(
        item_in: ItemCalculationInput,
        materials_map: Dict[str, Material],
        post_procs_map: Dict[str, PostProcess]
    ) -> Tuple[Material, PostProcess]:
        """Resuelve el material y post-proceso de una pieza aplicando fallbacks seguros de catálogo."""
        mat = materials_map.get(item_in.material)
        if not mat:
            mat = materials_map.get("PLA+") or Material(
                name=item_in.material, cost_per_kg=15000.0, difficulty_factor=1.0
            )
        post = post_procs_map.get(item_in.post_proceso)
        if not post:
            post = post_procs_map.get("Ninguno") or PostProcess(
                name=item_in.post_proceso, cost_per_piece=0.0
            )
        return mat, post

    @classmethod
    def _aggregate_items_breakdown(
        cls,
        order: OrderCalculationInput,
        rates: GeneralRates,
        service: ServiceType,
        materials_map: Dict[str, Material],
        post_procs_map: Dict[str, PostProcess],
        discounts: Optional[List[QuantityDiscount]]
    ) -> List[ItemCalculationBreakdown]:
        """Calcula el listado completo de desgloses por pieza garantizando al menos un ítem."""
        input_items = order.items if order.items else [ItemCalculationInput()]
        items_breakdowns: List[ItemCalculationBreakdown] = []
        for item_in in input_items:
            mat, post = cls._resolve_item_catalogs(item_in, materials_map, post_procs_map)
            items_breakdowns.append(cls.compute_item(
                item=item_in,
                rates=rates,
                material=mat,
                post_proc=post,
                service=service,
                discounts=discounts
            ))
        return items_breakdowns

    @classmethod
    def _aggregate_hardware_breakdown(
        cls,
        hardware_inputs: Optional[List[HardwareCalculationInput]],
        rates: GeneralRates
    ) -> List[HardwareCalculationBreakdown]:
        """Calcula el desglose de componentes de ferretería e insumos con descripción válida."""
        return [
            cls.compute_hardware_item(hw=hw_in, rates=rates)
            for hw_in in (hardware_inputs or [])
            if hw_in.nombre_insumo and hw_in.nombre_insumo.strip()
        ]

    @staticmethod
    def _calculate_order_totals(
        order: OrderCalculationInput,
        rates: GeneralRates,
        service: ServiceType,
        urgency: UrgencyOption,
        delivery: DeliveryMethod,
        subtotal_piezas_neto: int,
        subtotal_hardware_neto: int
    ) -> Dict[str, int]:
        """Consolida subtotales operacionales, recargos de urgencia, despacho, ajustes e IVA."""
        subtotal_cad_neto = (
            int(round(order.horas_diseno_cad * rates.tarifa_hora_cad))
            if service.includes_design else 0
        )
        subtotal_operacional = subtotal_piezas_neto + subtotal_cad_neto + subtotal_hardware_neto
        recargo_urgencia_clp = int(round(subtotal_operacional * (urgency.surcharge_percent / 100.0)))
        embalaje_clp = int(round(delivery.packaging_cost))
        ajuste_manual = int(round(order.ajuste_manual))
        total_neto = subtotal_operacional + recargo_urgencia_clp + embalaje_clp + ajuste_manual
        iva_clp = (
            int(round(total_neto * (rates.tasa_iva / 100.0)))
            if order.aplica_iva == "Con IVA" else 0
        )
        return {
            "subtotal_cad_neto": subtotal_cad_neto,
            "subtotal_operacional": subtotal_operacional,
            "recargo_urgencia_clp": recargo_urgencia_clp,
            "embalaje_clp": embalaje_clp,
            "ajuste_manual": ajuste_manual,
            "total_neto": total_neto,
            "iva_clp": iva_clp,
            "total_final": total_neto + iva_clp,
        }

    @classmethod
    def compute_order(
        cls,
        order: OrderCalculationInput,
        rates: GeneralRates,
        service: ServiceType,
        urgency: UrgencyOption,
        delivery: DeliveryMethod,
        materials_map: Dict[str, Material],
        post_procs_map: Dict[str, PostProcess],
        discounts: Optional[List[QuantityDiscount]] = None
    ) -> OrderCalculationBreakdown:
        """Agrega todas las piezas e insumos calculados e incorpora modificadores globales de orden."""
        items_breakdowns = cls._aggregate_items_breakdown(
            order, rates, service, materials_map, post_procs_map, discounts
        )
        hardware_breakdowns = cls._aggregate_hardware_breakdown(order.hardware_items, rates)
        subtotal_piezas_neto = sum(it.subtotal_pieza_neto for it in items_breakdowns)
        subtotal_hardware_neto = sum(hw.subtotal_neto_clp for hw in hardware_breakdowns)
        totals = cls._calculate_order_totals(
            order, rates, service, urgency, delivery, subtotal_piezas_neto, subtotal_hardware_neto
        )

        return OrderCalculationBreakdown(
            items=items_breakdowns,
            hardware_items=hardware_breakdowns,
            total_piezas_unidades=sum(it.cantidad for it in items_breakdowns),
            peso_total_gramos=round(sum(it.peso_subtotal_gramos for it in items_breakdowns), 2),
            tiempo_total_horas=round(sum(it.tiempo_subtotal_horas for it in items_breakdowns), 2),
            subtotal_piezas_neto=subtotal_piezas_neto,
            subtotal_hardware_neto=subtotal_hardware_neto,
            urgencia_surcharge_percent=urgency.surcharge_percent,
            tasa_iva_percent=rates.tasa_iva,
            aplica_iva=order.aplica_iva,
            plazo_entrega_estimado=urgency.estimated_turnaround,
            **totals,
        )
