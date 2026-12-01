from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, UploadFile
from fastapi.responses import HTMLResponse

from app.analysis.layout import LayoutParams, generate_layout
from app.analysis.optimizer import DEFAULT_MAX_VARIANTS, optimize
from app.analysis.recommendations import recommendations
from app.analysis.report import render_report
from app.analysis.seating import auto_seat
from app.api import storage
from app.core.analysis import AnalysisResult
from app.core.optimization import OptimizeResult, Recommendation
from app.core.room25d import Room25D
from app.engine import analyze

router = APIRouter()
SAMPLES = Path(__file__).resolve().parents[3] / "samples"


def _load(room_id: str) -> Room25D:
    try:
        return storage.load(room_id)
    except KeyError:
        raise HTTPException(404, f"salón '{room_id}' no existe") from None


@router.get("/samples")
def list_samples() -> list[str]:
    return sorted(p.stem for p in SAMPLES.glob("*.json"))


@router.get("/samples/{name}")
def get_sample(name: str) -> Room25D:
    if name not in list_samples():
        raise HTTPException(404, f"sample '{name}' no existe")
    return Room25D.model_validate_json((SAMPLES / f"{name}.json").read_text())


@router.get("/rooms")
def list_rooms() -> list[dict[str, str]]:
    return storage.list_rooms()


@router.post("/rooms", status_code=201)
def create_room(room: Room25D) -> dict[str, str]:
    return {"id": storage.save(room)}


@router.get("/rooms/{room_id}")
def get_room(room_id: str) -> Room25D:
    return _load(room_id)


@router.put("/rooms/{room_id}")
def put_room(room_id: str, room: Room25D) -> Room25D:
    _load(room_id)
    storage.save(room, room_id)
    return room


@router.post("/rooms/{room_id}/analyze")
def analyze_room(room_id: str) -> AnalysisResult:
    return analyze(_load(room_id))


@router.post("/rooms/{room_id}/auto-seat")
def auto_seat_room(room_id: str) -> Room25D:
    room = auto_seat(_load(room_id))
    storage.save(room, room_id)
    return room


# Variantes sin estado: el editor analiza lo que tiene en pantalla sin guardarlo antes.
@router.post("/analyze")
def analyze_inline(room: Room25D) -> AnalysisResult:
    return analyze(room)


@router.post("/auto-seat")
def auto_seat_inline(room: Room25D) -> Room25D:
    return auto_seat(room)


MAX_UPLOAD = 200 * 1024 * 1024  # 200 MB


@router.post("/import")
def import_scan(file: UploadFile) -> Room25D:  # def (no async): Open3D es CPU, va al threadpool
    """Escaneo (GLB/OBJ/PLY/USDZ/RoomPlan JSON) -> Room25D propuesto, con confidence por objeto."""
    from app.importers import import_file  # import diferido: Open3D tarda en cargar

    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "archivo demasiado grande (máx. 200 MB)")
    try:
        return import_file(file.filename or "", data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


# --- Recomendaciones, optimizador y reporte ---
# Estas rutas re-analizan el salón cientos de veces: tope más estricto que el del contrato.
MAX_OPTIMIZE_COST = 3_000_000


def _cheap(room: Room25D) -> Room25D:
    if room.analysis_cost() > MAX_OPTIMIZE_COST:
        raise HTTPException(
            422, "salón demasiado grande para optimizar: aumenta grid_resolution (p. ej. 0.2 m)"
        )
    return room


MaxVariants = Annotated[int, Query(ge=1, le=2000)]


@router.post("/rooms/{room_id}/optimize")
def optimize_room(room_id: str, max_variants: MaxVariants = DEFAULT_MAX_VARIANTS) -> OptimizeResult:
    return optimize(_cheap(_load(room_id)), max_variants)


@router.post("/optimize")
def optimize_inline(
    room: Room25D, max_variants: MaxVariants = DEFAULT_MAX_VARIANTS
) -> OptimizeResult:
    return optimize(_cheap(room), max_variants)


@router.post("/recommendations")
def recommendations_inline(room: Room25D) -> list[Recommendation]:
    return recommendations(_cheap(room), analyze(room))


@router.get("/rooms/{room_id}/report", response_class=HTMLResponse)
def report_room(room_id: str) -> HTMLResponse:
    return HTMLResponse(render_report(_cheap(_load(room_id))))


@router.post("/report", response_class=HTMLResponse)
def report_inline(room: Room25D) -> HTMLResponse:
    return HTMLResponse(render_report(_cheap(room)))


@router.post("/layout")
def layout(params: LayoutParams) -> Room25D:
    """Salón por parámetros (filas × columnas): modo "Desde video (asistido)" sin escáner."""
    return generate_layout(params)
