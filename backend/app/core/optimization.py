"""Contratos de salida de recomendaciones y del optimizador (app.analysis)."""

from typing import Literal

from pydantic import BaseModel

from app.core.analysis import Summary
from app.core.room25d import Room25D


class Recommendation(BaseModel):
    kind: Literal["summary", "observer", "student_at_risk", "occluder", "walk_point", "ok"]
    message: str
    severity: Literal["info", "warning", "critical"]
    target_ids: list[str] = []
    # Reducción de zona ciega (m²) medida re-analizando el salón con el cambio sugerido.
    estimated_gain_m2: float | None = None


class Change(BaseModel):
    kind: Literal["move_observer", "add_observer", "move_teacher_desk", "raise_platform"]
    target_id: str
    description: str


class Variant(BaseModel):
    description: str
    changes: list[Change]
    room: Room25D
    summary: Summary
    # Variante - original: negativo = menos zona ciega / menos alumnos en riesgo.
    delta_unsupervised_m2: float
    delta_unsupervised_fraction: float
    delta_students_at_risk: int
    explanation: str


class OptimizeResult(BaseModel):
    baseline: Summary
    variants: list[Variant]  # top N por unsupervised_fraction (menor primero), solo las que mejoran
    evaluated: int  # variantes evaluadas en total
    compute_ms: float
