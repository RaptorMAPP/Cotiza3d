"""
Servicio Modular de Análisis Geométrico 3D (STL Binario/ASCII y 3MF) para Cotiza3D.
Calcula volumen real de malla (cm³), dimensiones de caja limitadora (mm), gramos estimados
según densidad específica del polímero multiplicada por el factor de relleno/perímetros,
y longitud estimada de filamento Ø1.75mm sin bloquear el servidor.
"""

import io
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple
from pydantic import BaseModel

MATERIAL_DENSITIES_G_CM3: Dict[str, float] = {
    "pla": 1.24,
    "pla+": 1.24,
    "petg": 1.27,
    "petg-cf": 1.30,
    "petg-cf / fibra de carbono": 1.30,
    "tpu": 1.21,
    "tpu flexible": 1.21,
    "nylon": 1.14,
    "abs": 1.05,
    "asa": 1.07,
}

SLICER_NOTICE_ES = (
    "Estimación geométrica referencial — validar gramos y horas exactas "
    "en su laminador (OrcaSlicer / PrusaSlicer)"
)
SLICER_NOTICE_EN = (
    "Reference geometric estimate — verify exact grams and print hours "
    "in your slicer (OrcaSlicer / PrusaSlicer)"
)


class STLAnalysisResult(BaseModel):
    """Resultado estructurado del análisis volumétrico y estimación referencial de una pieza 3D."""

    filename: str
    part_name: str
    format: str
    is_exact_mesh: bool
    triangles: int
    bbox_mm: Tuple[float, float, float]
    solid_volume_cm3: float
    material: str
    density_g_cm3: float
    infill_factor: float
    estimated_grams: float
    estimated_hours: float
    filament_meters_175mm: float
    warning_es: str = SLICER_NOTICE_ES
    warning_en: str = SLICER_NOTICE_EN


def _signed_tetra_volume(
    v1: Tuple[float, float, float],
    v2: Tuple[float, float, float],
    v3: Tuple[float, float, float],
) -> float:
    """Calcula el volumen signado del tetraedro formado por un triángulo y el origen (en mm³)."""
    cross_x = v2[1] * v3[2] - v2[2] * v3[1]
    cross_y = v2[2] * v3[0] - v2[0] * v3[2]
    cross_z = v2[0] * v3[1] - v2[1] * v3[0]
    return (v1[0] * cross_x + v1[1] * cross_y + v1[2] * cross_z) / 6.0


def _update_bounds(bounds: List[float], x: float, y: float, z: float) -> None:
    """Actualiza en sitio los límites [min_x, max_x, min_y, max_y, min_z, max_z]."""
    if x < bounds[0]:
        bounds[0] = x
    if x > bounds[1]:
        bounds[1] = x
    if y < bounds[2]:
        bounds[2] = y
    if y > bounds[3]:
        bounds[3] = y
    if z < bounds[4]:
        bounds[4] = z
    if z > bounds[5]:
        bounds[5] = z


def _bounds_to_dims(bounds: List[float]) -> Tuple[float, float, float]:
    """Convierte los límites acumulados a dimensiones positivas (X, Y, Z) en milímetros."""
    if bounds[0] == float("inf"):
        return (0.0, 0.0, 0.0)
    return (
        round(max(0.0, bounds[1] - bounds[0]), 1),
        round(max(0.0, bounds[3] - bounds[2]), 1),
        round(max(0.0, bounds[5] - bounds[4]), 1),
    )


def _is_binary_stl(data: bytes) -> bool:
    """Determina si un buffer STL corresponde a formato binario estándar de 80+4+50*N bytes."""
    if len(data) < 84:
        return False
    tri_count = struct.unpack_from("<I", data, 80)[0]
    expected_len = 84 + (tri_count * 50)
    if expected_len == len(data):
        return True
    sample = data[:256].lstrip()
    if sample.lower().startswith(b"solid") and b"facet" in sample.lower():
        return False
    return 0 < tri_count and expected_len <= len(data) <= expected_len + 4


class STLAnalyzerService:
    """Analizador geométrico sin dependencias pesadas para archivos STL y 3MF."""

    @staticmethod
    def resolve_material_density(material_name: str) -> float:
        """Obtiene la densidad física (g/cm³) según el nombre del polímero seleccionado."""
        key = str(material_name or "PLA+").strip().lower()
        if key in MATERIAL_DENSITIES_G_CM3:
            return MATERIAL_DENSITIES_G_CM3[key]
        for token, density in MATERIAL_DENSITIES_G_CM3.items():
            if token in key:
                return density
        return 1.24

    @staticmethod
    def parse_binary_stl(data: bytes) -> Tuple[float, Tuple[float, float, float], int]:
        """Extrae volumen (cm³), caja limitadora (mm) y conteo de triángulos desde un STL binario."""
        tri_count = struct.unpack_from("<I", data, 80)[0]
        usable_end = 84 + min(tri_count, (len(data) - 84) // 50) * 50
        vol_mm3 = 0.0
        bounds = [float("inf"), float("-inf"), float("inf"), float("-inf"), float("inf"), float("-inf")]
        count = 0
        for unpacked in struct.iter_unpack("<12fH", data[84:usable_end]):
            v1 = (unpacked[3], unpacked[4], unpacked[5])
            v2 = (unpacked[6], unpacked[7], unpacked[8])
            v3 = (unpacked[9], unpacked[10], unpacked[11])
            vol_mm3 += _signed_tetra_volume(v1, v2, v3)
            _update_bounds(bounds, *v1)
            _update_bounds(bounds, *v2)
            _update_bounds(bounds, *v3)
            count += 1
        return abs(vol_mm3) / 1000.0, _bounds_to_dims(bounds), count

    @staticmethod
    def parse_ascii_stl(data: bytes) -> Tuple[float, Tuple[float, float, float], int]:
        """Extrae volumen (cm³), caja limitadora (mm) y triángulos desde un STL ASCII."""
        text = data.decode("utf-8", errors="ignore")
        verts: List[Tuple[float, float, float]] = []
        bounds = [float("inf"), float("-inf"), float("inf"), float("-inf"), float("inf"), float("-inf")]
        vol_mm3 = 0.0
        tri_count = 0
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped.lower().startswith("vertex"):
                continue
            parts = stripped.split()
            if len(parts) < 4:
                continue
            pt = (float(parts[1]), float(parts[2]), float(parts[3]))
            _update_bounds(bounds, *pt)
            verts.append(pt)
            if len(verts) == 3:
                vol_mm3 += _signed_tetra_volume(verts[0], verts[1], verts[2])
                verts.clear()
                tri_count += 1
        return abs(vol_mm3) / 1000.0, _bounds_to_dims(bounds), tri_count

    @staticmethod
    def parse_3mf_archive(data: bytes) -> Tuple[float, Tuple[float, float, float], int]:
        """Extrae volumen (cm³) y dimensiones (mm) desde el modelo XML interno de un archivo .3mf."""
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            model_files = [n for n in zf.namelist() if n.lower().endswith(".model")]
            if not model_files:
                return 0.0, (0.0, 0.0, 0.0), 0
            root = ET.fromstring(zf.read(model_files[0]))

        bounds = [float("inf"), float("-inf"), float("inf"), float("-inf"), float("inf"), float("-inf")]
        vol_mm3 = 0.0
        tri_count = 0
        for mesh in root.iter():
            if not mesh.tag.endswith("mesh"):
                continue
            vertices = [
                (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                for v in mesh.iter() if v.tag.endswith("vertex")
            ]
            for vx, vy, vz in vertices:
                _update_bounds(bounds, vx, vy, vz)
            for tri in mesh.iter():
                if tri.tag.endswith("triangle"):
                    i1, i2, i3 = int(tri.attrib["v1"]), int(tri.attrib["v2"]), int(tri.attrib["v3"])
                    vol_mm3 += _signed_tetra_volume(vertices[i1], vertices[i2], vertices[i3])
                    tri_count += 1
        return abs(vol_mm3) / 1000.0, _bounds_to_dims(bounds), tri_count

    @classmethod
    def _extract_geometry(cls, ext: str, data: bytes) -> Tuple[float, Tuple[float, float, float], int, bool]:
        """Despacha el buffer hacia el parser geométrico adecuado o heurística de respaldo."""
        try:
            if ext == "stl":
                vol, bbox, tris = cls.parse_binary_stl(data) if _is_binary_stl(data) else cls.parse_ascii_stl(data)
                if tris > 0 and vol > 0:
                    return vol, bbox, tris, True
            elif ext == "3mf":
                vol, bbox, tris = cls.parse_3mf_archive(data)
                if tris > 0 and vol > 0:
                    return vol, bbox, tris, True
        except Exception:
            pass
        fallback_cm3 = max(5.0, min(450.0, (len(data) / (1024.0 * 1024.0)) * 38.0 + 18.0))
        return fallback_cm3, (0.0, 0.0, 0.0), 0, False

    @classmethod
    def analyze_file(
        cls,
        filename: str,
        data: bytes,
        material: str = "PLA+",
        infill_factor: float = 0.35,
    ) -> STLAnalysisResult:
        """Calcula volumen sólido, peso estimado ajustado por relleno/perímetros y horas referenciales."""
        path_obj = Path(filename or "pieza.stl")
        ext = path_obj.suffix.lower().lstrip(".") or "stl"
        clean_name = path_obj.stem.replace("_", " ").replace("-", " ").strip() or "Pieza 3D"
        clamped_infill = max(0.05, min(1.0, float(infill_factor or 0.35)))
        density = cls.resolve_material_density(material)

        solid_cm3, bbox_mm, tris, is_exact = cls._extract_geometry(ext, data)
        effective_cm3 = solid_cm3 * clamped_infill
        est_grams = max(1.0, round(effective_cm3 * density, 1))
        est_hours = max(0.2, round((est_grams / 14.0) + 0.15, 1))
        area_175_mm2 = math.pi * ((1.75 / 2.0) ** 2)
        filament_m = round((effective_cm3 * 1000.0) / area_175_mm2 / 1000.0, 2)

        return STLAnalysisResult(
            filename=path_obj.name,
            part_name=clean_name,
            format=ext.upper(),
            is_exact_mesh=is_exact,
            triangles=tris,
            bbox_mm=bbox_mm,
            solid_volume_cm3=round(solid_cm3, 2),
            material=material,
            density_g_cm3=density,
            infill_factor=round(clamped_infill, 2),
            estimated_grams=est_grams,
            estimated_hours=est_hours,
            filament_meters_175mm=filament_m,
        )
