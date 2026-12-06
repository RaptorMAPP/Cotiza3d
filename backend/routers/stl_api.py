"""
Enrutador REST para Inspección y Cubicación Volumétrica de Archivos 3D (STL / 3MF / STEP / OBJ).
"""

from typing import List
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.services.profile_service import ProfileService
from backend.services.stl_analyzer import STLAnalysisResult, STLAnalyzerService

stl_api_router = APIRouter(prefix="/api/stl", tags=["Analizador STL"])
VALID_3D_EXTENSIONS = {".stl", ".3mf", ".step", ".stp", ".obj"}
MAX_MODEL_FILE_BYTES = 80 * 1024 * 1024


@stl_api_router.post(
    "/analyze",
    response_model=List[STLAnalysisResult],
    summary="Analiza mallas 3D subidas y estima peso/horas según densidad y factor de relleno"
)
async def analyze_3d_files(
    files: List[UploadFile] = File(...),
    material: str = Form("PLA+"),
    infill_factor: float = Form(0.0),
    db: Session = Depends(get_db),
) -> List[STLAnalysisResult]:
    """Procesa uno o múltiples archivos 3D devolviendo volumen (cm³), gramos y horas referenciales."""
    effective_infill = infill_factor
    if effective_infill <= 0.0:
        profile = ProfileService.get_active_profile(db)
        effective_infill = profile.infill_factor or 0.35

    results: List[STLAnalysisResult] = []
    for upload in files:
        if not upload.filename:
            continue
        lower_name = upload.filename.lower()
        if not any(lower_name.endswith(ext) for ext in VALID_3D_EXTENSIONS):
            continue
        raw_bytes = await upload.read()
        if len(raw_bytes) > MAX_MODEL_FILE_BYTES:
            raise HTTPException(status_code=413, detail=f"Archivo {upload.filename} excede el límite de 80 MB.")
        results.append(STLAnalyzerService.analyze_file(
            filename=upload.filename,
            data=raw_bytes,
            material=material,
            infill_factor=effective_infill,
        ))
    return results
