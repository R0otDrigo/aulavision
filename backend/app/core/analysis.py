"""Contrato de salida del análisis de visibilidad (lo produce app.engine.analyze)."""

from typing import Literal

from pydantic import BaseModel

from app.core.room25d import Point2


class VisibilityGrid(BaseModel):
    """Grilla de visibilidad combinada [0..1]. values[row][col]; row 0 = y más baja.

    El centro de la celda (row, col) es origin + resolution * (col + 0.5, row + 0.5).
    None = celda fuera del contorno del salón.
    """

    origin: Point2
    resolution: float
    cols: int
    rows: int
    values: list[list[float | None]]


class BlindZone(BaseModel):
    exterior: list[Point2]
    holes: list[list[Point2]] = []
    area_m2: float


class StudentVisibility(BaseModel):
    person_id: str
    desk_id: str | None
    visible_fraction: float  # fracción del área de la mesa con visibilidad >= visible_threshold
    occluded_by: list[str]  # ids de personas/objetos que tapan su mesa, del más al menos influyente


class Occluder(BaseModel):
    id: str
    kind: Literal["person", "object"]
    blind_area_m2: float  # área que deja de ser visible (ponderada por time_weight) por su culpa


class Summary(BaseModel):
    total_area_m2: float
    unsupervised_area_m2: float
    unsupervised_fraction: float
    students_at_risk: int  # alumnos con visible_fraction < 0.5
    compute_ms: float


class AnalysisResult(BaseModel):
    visibility_grid: VisibilityGrid
    blind_zones: list[BlindZone]
    per_student: list[StudentVisibility]
    occluders_ranking: list[Occluder]
    summary: Summary
