"""
Motor de Cálculo Matemático para Cotizaciones Multi-Pieza en matriz3dlab.
Implementa el cálculo analítico a nivel de cada ítem (line-item) y la agregación consolidada
del pedido (Order level) con redondeo limpio a CLP enteros y preservación de todas las fórmulas de taller.
"""

from typing import List, Optional, Dict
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


class QuotingEngine:
    """Calculadora técnica y financiera para piezas individuales y órdenes multi-pieza."""

    @staticmethod
    def get_quantity_discount_percent(quantity: int, discounts: Optional[List[QuantityDiscount]] = None) -> float:
        """
        Determina el porcentaje de descuento por volumen según la escala oficial:
        1 a 4 unidades: 0%
        5 a 9 unidades: 5%
        10 a 24 unidades: 10%
        25 a 49 unidades: 15%
        50+ unidades: 20%
        """
        if discounts:
            for d in discounts:
                if d.max_units is not None:
                    if d.min_units <= quantity <= d.max_units:
                        return float(d.discount_percent)
                else:
                    if quantity >= d.min_units:
                        return float(d.discount_percent)

        if quantity >= 50:
            return 20.0
        elif quantity >= 25:
            return 15.0
        elif quantity >= 10:
            return 10.0
        elif quantity >= 5:
            return 5.0
        return 0.0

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
        """
        Calcula las variables financieras y técnicas de una pieza individual:
        1. Costo Material = ((Gramos / 1000) * Precio_Kg * (1 + Merma)) * Factor_Dificultad
        2. Costo Máquina = Horas_Impresión * Tarifa_Hora_Máquina
        3. Costo Producción Unitario = Costo Material + Costo Máquina
        4. Precio Impresión Unitario Base = Costo Producción Unitario * (1 + Margen Producción %)
        5. Descuento por Volumen = Subtotal Bruto * Descuento %
        6. Subtotal Impresión Neto = Subtotal Bruto - Descuento
        7. Costo Post-Proceso = Tarifa Post-Proceso * Cantidad
        8. Subtotal Pieza Neto = Subtotal Impresión Neto + Costo Post-Proceso
        """
        includes_printing = service.includes_printing
        qty = max(1, item.cantidad)

        # 1. Costo de material unitario
        if includes_printing:
            merma_factor = 1.0 + (rates.merma_material / 100.0)
            base_material = (item.gramos_por_pieza / 1000.0) * material.cost_per_kg * merma_factor
            unit_material_cost = int(round(base_material * material.difficulty_factor))
        else:
            unit_material_cost = 0

        # 2. Costo de máquina unitario
        if includes_printing:
            unit_machine_cost = int(round(item.horas_impresion_por_pieza * rates.tarifa_hora_maquina))
        else:
            unit_machine_cost = 0

        # 3. Costo de producción base unitario
        unit_production_cost = unit_material_cost + unit_machine_cost

        # 4. Precio base de impresión unitario con margen
        margen_factor = 1.0 + (rates.margen_produccion / 100.0)
        unit_base_print_price = int(round(unit_production_cost * margen_factor))

        # 5. Descuento por escala de cantidad
        descuento_porcentaje = cls.get_quantity_discount_percent(qty, discounts)
        subtotal_impresion_bruto = unit_base_print_price * qty
        descuento_monto = int(round(subtotal_impresion_bruto * (descuento_porcentaje / 100.0)))
        precio_impresion_neto_total = subtotal_impresion_bruto - descuento_monto

        # 6. Post-Proceso
        costo_post_proceso_total = int(round(post_proc.cost_per_piece * qty))

        # 7. Subtotal pieza neto
        subtotal_pieza_neto = precio_impresion_neto_total + costo_post_proceso_total

        # Subtotales físicos
        peso_subtotal_gramos = round(item.gramos_por_pieza * qty, 2)
        tiempo_subtotal_horas = round(item.horas_impresion_por_pieza * qty, 2)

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
            costo_material_unitario=unit_material_cost,
            costo_maquina_unitario=unit_machine_cost,
            costo_produccion_unitario=unit_production_cost,
            precio_impresion_unitario_base=unit_base_print_price,
            descuento_porcentaje=descuento_porcentaje,
            descuento_monto=descuento_monto,
            precio_impresion_neto_total=precio_impresion_neto_total,
            costo_post_proceso_total=costo_post_proceso_total,
            subtotal_pieza_neto=subtotal_pieza_neto,
            peso_subtotal_gramos=peso_subtotal_gramos,
            tiempo_subtotal_horas=tiempo_subtotal_horas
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
        - Subtotal = precio_unitario * cantidad
        """
        qty = max(1, hw.cantidad)
        unit_cost = max(0, int(round(hw.costo_unitario_clp)))

        if hw.aplicar_margen:
            margen_factor = 1.0 + (rates.margen_produccion / 100.0)
            unit_sale_price = int(round(unit_cost * margen_factor))
        else:
            unit_sale_price = unit_cost

        subtotal_neto = unit_sale_price * qty

        return HardwareCalculationBreakdown(
            nombre_insumo=hw.nombre_insumo.strip() or "Insumo / Hardware",
            cantidad=qty,
            costo_unitario_clp=unit_cost,
            aplicar_margen=hw.aplicar_margen,
            precio_unitario_venta_clp=unit_sale_price,
            subtotal_neto_clp=subtotal_neto
        )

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
        """
        Agrega todas las piezas calculadas e incorpora modificadores globales de orden:
        - Subtotal de piezas neto
        - Subtotal de hardware / componentes adicionales neto
        - Servicio de diseño / ingeniería CAD global
        - Recargo por urgencia sobre el subtotal de servicios
        - Embalaje / despacho
        - Ajuste manual
        - Cálculo de IVA y Total Final
        """
        items_breakdowns: List[ItemCalculationBreakdown] = []

        # Si no hay ítems en la entrada, generar al menos un ítem por defecto
        input_items = order.items if order.items else [ItemCalculationInput()]

        for item_in in input_items:
            mat = materials_map.get(item_in.material)
            if not mat:
                mat = materials_map.get("PLA+") or Material(name=item_in.material, cost_per_kg=15000.0, difficulty_factor=1.0)

            post = post_procs_map.get(item_in.post_proceso)
            if not post:
                post = post_procs_map.get("Ninguno") or PostProcess(name=item_in.post_proceso, cost_per_piece=0.0)

            breakdown_item = cls.compute_item(
                item=item_in,
                rates=rates,
                material=mat,
                post_proc=post,
                service=service,
                discounts=discounts
            )
            items_breakdowns.append(breakdown_item)

        # 1. Agregados físicos y de piezas
        total_piezas_unidades = sum(it.cantidad for it in items_breakdowns)
        peso_total_gramos = round(sum(it.peso_subtotal_gramos for it in items_breakdowns), 2)
        tiempo_total_horas = round(sum(it.tiempo_subtotal_horas for it in items_breakdowns), 2)
        subtotal_piezas_neto = sum(it.subtotal_pieza_neto for it in items_breakdowns)

        # 2. Hardware e Insumos Adicionales
        hardware_breakdowns: List[HardwareCalculationBreakdown] = []
        for hw_in in (order.hardware_items or []):
            if hw_in.nombre_insumo and hw_in.nombre_insumo.strip():
                hardware_breakdowns.append(cls.compute_hardware_item(hw=hw_in, rates=rates))

        subtotal_hardware_neto = sum(hw.subtotal_neto_clp for hw in hardware_breakdowns)

        # 3. Servicio de Diseño CAD (Global de la Orden)
        if service.includes_design:
            subtotal_cad_neto = int(round(order.horas_diseno_cad * rates.tarifa_hora_cad))
        else:
            subtotal_cad_neto = 0

        # 4. Subtotal Operacional / Servicios (Piezas 3D + CAD + Hardware)
        subtotal_operacional = subtotal_piezas_neto + subtotal_cad_neto + subtotal_hardware_neto

        # 5. Recargo de Urgencia sobre el Subtotal Operacional
        urgency_percent = urgency.surcharge_percent
        recargo_urgencia_clp = int(round(subtotal_operacional * (urgency_percent / 100.0)))

        # 6. Embalaje y Ajustes Manuales
        embalaje_clp = int(round(delivery.packaging_cost))
        ajuste_manual = int(round(order.ajuste_manual))

        # 7. Total Neto e IVA
        total_neto = subtotal_operacional + recargo_urgencia_clp + embalaje_clp + ajuste_manual

        if order.aplica_iva == "Con IVA":
            iva_clp = int(round(total_neto * (rates.tasa_iva / 100.0)))
        else:
            iva_clp = 0

        total_final = total_neto + iva_clp

        return OrderCalculationBreakdown(
            items=items_breakdowns,
            hardware_items=hardware_breakdowns,
            total_piezas_unidades=total_piezas_unidades,
            peso_total_gramos=peso_total_gramos,
            tiempo_total_horas=tiempo_total_horas,
            subtotal_piezas_neto=subtotal_piezas_neto,
            subtotal_cad_neto=subtotal_cad_neto,
            subtotal_hardware_neto=subtotal_hardware_neto,
            subtotal_operacional=subtotal_operacional,
            urgencia_surcharge_percent=urgency_percent,
            recargo_urgencia_clp=recargo_urgencia_clp,
            embalaje_clp=embalaje_clp,
            ajuste_manual=ajuste_manual,
            total_neto=total_neto,
            tasa_iva_percent=rates.tasa_iva,
            iva_clp=iva_clp,
            total_final=total_final,
            aplica_iva=order.aplica_iva,
            plazo_entrega_estimado=urgency.estimated_turnaround
        )
