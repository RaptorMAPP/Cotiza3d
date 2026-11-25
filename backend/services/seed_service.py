"""
Servicio para el Sembrado Inicial de Catálogos y Parámetros en matriz3dlab.
Aplica comprobación estricta 'Insert-Only-If-Empty' para proteger configuraciones existentes.
"""

from sqlalchemy.orm import Session
from backend.models.parameters import (
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod,
    QuantityDiscount
)
from backend.logger import logger


class SeedService:
    """Gestiona el sembrado de catálogos y tarifas iniciales del taller."""

    @classmethod
    def seed_all_catalogs(cls, db: Session) -> None:
        """Siembra todas las tablas de parámetros requeridas según las especificaciones exactas."""
        # 1. Catálogo de Materiales
        if db.query(Material).count() == 0:
            materials = [
                Material(name="No estoy seguro (asesoría)", cost_per_kg=17000.0, difficulty_factor=1.00),
                Material(name="PLA+", cost_per_kg=15000.0, difficulty_factor=1.00),
                Material(name="PETG", cost_per_kg=17000.0, difficulty_factor=1.00),
                Material(name="PETG-CF / fibra de carbono", cost_per_kg=35000.0, difficulty_factor=1.20),
                Material(name="TPU flexible", cost_per_kg=22000.0, difficulty_factor=1.30),
                Material(name="Nylon", cost_per_kg=30000.0, difficulty_factor=1.30),
            ]
            db.add_all(materials)
            logger.info("Catálogo de Materiales sembrado (%d registros).", len(materials))

        # 2. Tipos de Servicio
        if db.query(ServiceType).count() == 0:
            services = [
                ServiceType(name="Solo impresión 3D", includes_printing=True, includes_design=False),
                ServiceType(name="Diseño CAD + impresión 3D", includes_printing=True, includes_design=True),
                ServiceType(name="Solo diseño 3D / digitalización CAD", includes_printing=False, includes_design=True),
            ]
            db.add_all(services)
            logger.info("Tipos de Servicio sembrados (%d registros).", len(services))

        # 3. Opciones de Post-Proceso
        if db.query(PostProcess).count() == 0:
            post_procs = [
                PostProcess(name="Ninguno", cost_per_piece=0.0),
                PostProcess(name="Lijado básico", cost_per_piece=1500.0),
                PostProcess(name="Lijado + imprimación", cost_per_piece=3500.0),
                PostProcess(name="Pintura completa", cost_per_piece=6000.0),
            ]
            db.add_all(post_procs)
            logger.info("Opciones de Post-Proceso sembradas (%d registros).", len(post_procs))

        # 4. Urgencia y Plazos
        if db.query(UrgencyOption).count() == 0:
            urgencies = [
                UrgencyOption(name="Normal", surcharge_percent=0.0, estimated_turnaround="3 a 5 días hábiles"),
                UrgencyOption(name="Urgente", surcharge_percent=30.0, estimated_turnaround="Por confirmar (evaluación express)"),
                UrgencyOption(name="Solo cotizando", surcharge_percent=0.0, estimated_turnaround="Según evaluación de factibilidad"),
            ]
            db.add_all(urgencies)
            logger.info("Opciones de Urgencia sembradas (%d registros).", len(urgencies))

        # 5. Métodos de Entrega
        if db.query(DeliveryMethod).count() == 0:
            deliveries = [
                DeliveryMethod(name="Retiro en taller (Buin)", packaging_cost=0.0),
                DeliveryMethod(name="Envío por pagar (Starken / Chilexpress / Blue Express)", packaging_cost=1500.0),
            ]
            db.add_all(deliveries)
            logger.info("Métodos de Entrega sembrados (%d registros).", len(deliveries))

        # 6. Escala de Descuento por Cantidad
        if db.query(QuantityDiscount).count() == 0:
            discounts = [
                QuantityDiscount(min_units=1, max_units=4, discount_percent=0.0),
                QuantityDiscount(min_units=5, max_units=9, discount_percent=5.0),
                QuantityDiscount(min_units=10, max_units=24, discount_percent=10.0),
                QuantityDiscount(min_units=25, max_units=49, discount_percent=15.0),
                QuantityDiscount(min_units=50, max_units=None, discount_percent=20.0),
            ]
            db.add_all(discounts)
            logger.info("Escala de Descuentos por Cantidad sembrada (%d rangos).", len(discounts))

        db.commit()
