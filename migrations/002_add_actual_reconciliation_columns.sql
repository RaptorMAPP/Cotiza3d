-- ==============================================================================
-- Migración 002: Columnas para Cierre Real de Producción (Actuals Reconciliation)
-- Base de Datos: PostgreSQL (matriz3dlab)
-- Naturaleza: Idempotente (IF NOT EXISTS), no destructiva sobre datos existentes.
-- ==============================================================================

-- 1. Métricas reales globales a nivel de Orden (Cotizacion)
ALTER TABLE cotizaciones 
ADD COLUMN IF NOT EXISTS horas_diseno_cad_reales FLOAT DEFAULT NULL;

ALTER TABLE cotizaciones 
ADD COLUMN IF NOT EXISTS costo_envio_embalaje_real_clp INTEGER DEFAULT NULL;

-- 2. Métricas reales de consumo a nivel de Pieza Impresa (CotizacionItem)
ALTER TABLE cotizacion_items 
ADD COLUMN IF NOT EXISTS gramos_reales_totales FLOAT DEFAULT NULL;

ALTER TABLE cotizacion_items 
ADD COLUMN IF NOT EXISTS horas_impresion_reales_totales FLOAT DEFAULT NULL;

-- Verificación de columnas creadas
COMMENT ON COLUMN cotizaciones.horas_diseno_cad_reales IS 'Horas reales efectivas de diseño o modelado CAD dedicadas al pedido';
COMMENT ON COLUMN cotizaciones.costo_envio_embalaje_real_clp IS 'Costo real efectivamente pagado en logística, flete o embalaje (CLP)';
COMMENT ON COLUMN cotizacion_items.gramos_reales_totales IS 'Gramos reales totales de filamento consumidos (incluye soportes e impresiones fallidas)';
COMMENT ON COLUMN cotizacion_items.horas_impresion_reales_totales IS 'Horas reales totales de máquina utilizadas en la fabricación de la partida';
