"""
Servicio para la Gestión y Sembrado Inicial de Tarifas y Catálogos en matriz3dlab.
Inicializa y administra la configuración de taller según el modelo del libro Excel.
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from backend.models.parameters import (
    GeneralRates,
    Material,
    ServiceType,
    PostProcess,
    UrgencyOption,
    DeliveryMethod,
    QuantityDiscount
)
from backend.schemas.parameters import GeneralRatesUpdate, MaterialCreate, MaterialUpdate
from backend.logger import logger


class ParameterService:
    """Gestiona la lectura, actualización y sembrado inicial de parámetros y catálogos."""

    @classmethod
    def get_or_create_general_rates(cls, db: Session) -> GeneralRates:
        """Obtiene las tarifas generales del taller o las inicializa con los valores exactos por defecto."""
        rates = db.query(GeneralRates).filter(GeneralRates.id == 1).first()
        if not rates:
            logger.info("Inicializando tarifas generales del taller por primera vez...")
            rates = GeneralRates(
                id=1,
                tarifa_hora_maquina=1000.0,       # 1.000 CLP/h
                tarifa_hora_cad=6000.0,           # 6.000 CLP/h
                margen_produccion=30.0,            # 30%
                merma_material=10.0,               # 10%
                costo_fijo_pedido=0.0,             # 0 CLP
                margen_minimo_aceptable=15.0,      # 15%
                tasa_iva=19.0,                     # 19%
                dias_validez_cotizacion=7,         # 7 días
                folio_actual=1001,
                nombre_taller="matriz3dlab",
                ubicacion_taller="Buin, Región Metropolitana, Chile",
                rut_empresa="76.987.654-3",
                correo_contacto="contacto@matriz3dlab.cl",
                telefono_whatsapp="+56 9 9876 5432",
                banco="Banco de Chile",
                tipo_cuenta="Cuenta Corriente",
                numero_cuenta="123-45678-00",
                titular_cuenta="matriz3dlab SpA",
                rut_titular="76.987.654-3",
                correo_pagos="pagos@matriz3dlab.cl",
                datos_transferencia="Banco de Chile | Cuenta Corriente: 123-45678-00 | RUT: 76.987.654-3 | matriz3dlab SpA | Enviar comprobante a pagos@matriz3dlab.cl"
            )
            db.add(rates)
            db.commit()
            db.refresh(rates)
            cls.seed_all_catalogs(db)
        else:
            # Asegurar que campos bancarios no queden nulos en registros existentes
            dirty = False
            if not getattr(rates, "banco", None):
                rates.banco = "Banco de Chile"
                dirty = True
            if not getattr(rates, "tipo_cuenta", None):
                rates.tipo_cuenta = "Cuenta Corriente"
                dirty = True
            if not getattr(rates, "numero_cuenta", None):
                rates.numero_cuenta = "123-45678-00"
                dirty = True
            if not getattr(rates, "titular_cuenta", None):
                rates.titular_cuenta = "matriz3dlab SpA"
                dirty = True
            if not getattr(rates, "rut_titular", None):
                rates.rut_titular = rates.rut_empresa or "76.987.654-3"
                dirty = True
            if not getattr(rates, "correo_pagos", None):
                rates.correo_pagos = rates.correo_contacto or "pagos@matriz3dlab.cl"
                dirty = True
            if dirty:
                db.commit()
                db.refresh(rates)
        return rates

    @classmethod
    def update_general_rates(cls, db: Session, update_data: GeneralRatesUpdate) -> GeneralRates:
        """Actualiza y persiste las tarifas generales."""
        rates = cls.get_or_create_general_rates(db)
        for key, value in update_data.model_dump(exclude_unset=True).items():
            setattr(rates, key, value)
        db.commit()
        db.refresh(rates)
        logger.info("Tarifas generales del taller actualizadas exitosamente.")
        return rates

    # ==================== Catálogos ====================

    @staticmethod
    def list_materials(db: Session, active_only: bool = True) -> List[Material]:
        query = db.query(Material)
        if active_only:
            query = query.filter(Material.is_active.is_(True))
        return query.order_by(Material.id).all()

    @staticmethod
    def list_service_types(db: Session) -> List[ServiceType]:
        return db.query(ServiceType).filter(ServiceType.is_active.is_(True)).order_by(ServiceType.id).all()

    @staticmethod
    def list_post_processes(db: Session) -> List[PostProcess]:
        return db.query(PostProcess).filter(PostProcess.is_active.is_(True)).order_by(PostProcess.id).all()

    @staticmethod
    def list_urgency_options(db: Session) -> List[UrgencyOption]:
        return db.query(UrgencyOption).filter(UrgencyOption.is_active.is_(True)).order_by(UrgencyOption.id).all()

    @staticmethod
    def list_delivery_methods(db: Session) -> List[DeliveryMethod]:
        return db.query(DeliveryMethod).filter(DeliveryMethod.is_active.is_(True)).order_by(DeliveryMethod.id).all()

    @staticmethod
    def list_quantity_discounts(db: Session) -> List[QuantityDiscount]:
        return db.query(QuantityDiscount).filter(QuantityDiscount.is_active.is_(True)).order_by(QuantityDiscount.min_units).all()

    # ==================== CRUD de Catálogos ====================

    @classmethod
    def save_material(
        cls,
        db: Session,
        material_id: Optional[int],
        name: str,
        cost_per_kg: float,
        difficulty_factor: float = 1.0,
        is_active: bool = True
    ) -> Material:
        """Crea o actualiza un material en el catálogo."""
        if material_id:
            mat = db.query(Material).filter(Material.id == material_id).first()
            if mat:
                mat.name = name.strip()
                mat.cost_per_kg = float(cost_per_kg)
                mat.difficulty_factor = float(difficulty_factor)
                mat.is_active = is_active
                db.commit()
                db.refresh(mat)
                return mat
        mat = Material(
            name=name.strip(),
            cost_per_kg=float(cost_per_kg),
            difficulty_factor=float(difficulty_factor),
            is_active=is_active
        )
        db.add(mat)
        db.commit()
        db.refresh(mat)
        return mat

    @classmethod
    def delete_material(cls, db: Session, material_id: int) -> bool:
        mat = db.query(Material).filter(Material.id == material_id).first()
        if mat:
            db.delete(mat)
            db.commit()
            return True
        return False

    @classmethod
    def save_service_type(
        cls,
        db: Session,
        service_id: Optional[int],
        name: str,
        includes_printing: bool,
        includes_design: bool,
        is_active: bool = True
    ) -> ServiceType:
        if service_id:
            st = db.query(ServiceType).filter(ServiceType.id == service_id).first()
            if st:
                st.name = name.strip()
                st.includes_printing = includes_printing
                st.includes_design = includes_design
                st.is_active = is_active
                db.commit()
                db.refresh(st)
                return st
        st = ServiceType(
            name=name.strip(),
            includes_printing=includes_printing,
            includes_design=includes_design,
            is_active=is_active
        )
        db.add(st)
        db.commit()
        db.refresh(st)
        return st

    @classmethod
    def delete_service_type(cls, db: Session, service_id: int) -> bool:
        st = db.query(ServiceType).filter(ServiceType.id == service_id).first()
        if st:
            db.delete(st)
            db.commit()
            return True
        return False

    @classmethod
    def save_post_process(
        cls,
        db: Session,
        post_id: Optional[int],
        name: str,
        cost_per_piece: float,
        is_active: bool = True
    ) -> PostProcess:
        if post_id:
            pp = db.query(PostProcess).filter(PostProcess.id == post_id).first()
            if pp:
                pp.name = name.strip()
                pp.cost_per_piece = float(cost_per_piece)
                pp.is_active = is_active
                db.commit()
                db.refresh(pp)
                return pp
        pp = PostProcess(name=name.strip(), cost_per_piece=float(cost_per_piece), is_active=is_active)
        db.add(pp)
        db.commit()
        db.refresh(pp)
        return pp

    @classmethod
    def delete_post_process(cls, db: Session, post_id: int) -> bool:
        pp = db.query(PostProcess).filter(PostProcess.id == post_id).first()
        if pp:
            db.delete(pp)
            db.commit()
            return True
        return False

    @classmethod
    def save_urgency_option(
        cls,
        db: Session,
        urgency_id: Optional[int],
        name: str,
        surcharge_percent: float,
        estimated_turnaround: str,
        is_active: bool = True
    ) -> UrgencyOption:
        if urgency_id:
            uo = db.query(UrgencyOption).filter(UrgencyOption.id == urgency_id).first()
            if uo:
                uo.name = name.strip()
                uo.surcharge_percent = float(surcharge_percent)
                uo.estimated_turnaround = estimated_turnaround.strip()
                uo.is_active = is_active
                db.commit()
                db.refresh(uo)
                return uo
        uo = UrgencyOption(
            name=name.strip(),
            surcharge_percent=float(surcharge_percent),
            estimated_turnaround=estimated_turnaround.strip(),
            is_active=is_active
        )
        db.add(uo)
        db.commit()
        db.refresh(uo)
        return uo

    @classmethod
    def delete_urgency_option(cls, db: Session, urgency_id: int) -> bool:
        uo = db.query(UrgencyOption).filter(UrgencyOption.id == urgency_id).first()
        if uo:
            db.delete(uo)
            db.commit()
            return True
        return False

    @classmethod
    def save_delivery_method(
        cls,
        db: Session,
        delivery_id: Optional[int],
        name: str,
        packaging_cost: float,
        is_active: bool = True
    ) -> DeliveryMethod:
        if delivery_id:
            dm = db.query(DeliveryMethod).filter(DeliveryMethod.id == delivery_id).first()
            if dm:
                dm.name = name.strip()
                dm.packaging_cost = float(packaging_cost)
                dm.is_active = is_active
                db.commit()
                db.refresh(dm)
                return dm
        dm = DeliveryMethod(name=name.strip(), packaging_cost=float(packaging_cost), is_active=is_active)
        db.add(dm)
        db.commit()
        db.refresh(dm)
        return dm

    @classmethod
    def delete_delivery_method(cls, db: Session, delivery_id: int) -> bool:
        dm = db.query(DeliveryMethod).filter(DeliveryMethod.id == delivery_id).first()
        if dm:
            db.delete(dm)
            db.commit()
            return True
        return False

    @classmethod
    def save_quantity_discount(
        cls,
        db: Session,
        discount_id: Optional[int],
        min_units: int,
        max_units: Optional[int],
        discount_percent: float,
        is_active: bool = True
    ) -> QuantityDiscount:
        if discount_id:
            qd = db.query(QuantityDiscount).filter(QuantityDiscount.id == discount_id).first()
            if qd:
                qd.min_units = int(min_units)
                qd.max_units = int(max_units) if max_units is not None else None
                qd.discount_percent = float(discount_percent)
                qd.is_active = is_active
                db.commit()
                db.refresh(qd)
                return qd
        qd = QuantityDiscount(
            min_units=int(min_units),
            max_units=int(max_units) if max_units is not None else None,
            discount_percent=float(discount_percent),
            is_active=is_active
        )
        db.add(qd)
        db.commit()
        db.refresh(qd)
        return qd

    @classmethod
    def delete_quantity_discount(cls, db: Session, discount_id: int) -> bool:
        qd = db.query(QuantityDiscount).filter(QuantityDiscount.id == discount_id).first()
        if qd:
            db.delete(qd)
            db.commit()
            return True
        return False

    # ==================== Sembrado Inicial de Catálogos ====================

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

