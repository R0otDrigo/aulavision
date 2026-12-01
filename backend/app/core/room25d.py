"""Contrato central Room25D: plano 2.5D de un salón (huellas 2D + alturas), en metros.

Origen (0,0) = esquina inferior izquierda del salón; eje Z hacia arriba.
Ángulos en grados, 0° = +X, sentido antihorario (90° = +Y).
"""

from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from shapely.geometry import Point, Polygon

Point2 = tuple[float, float]
MAX_GRID_CELLS = 1_000_000
# Costo ≈ celdas × obstáculos × observadores. El aula estándar cuesta ~0,9 M (≈ 30 ms);
# el tope deja margen ×20 y corta salones que colgarían el servidor.
MAX_ANALYSIS_COST = 20_000_000

ObjectType = Literal[
    "student_desk",
    "chair",
    "teacher_desk",
    "whiteboard",
    "wall",
    "column",
    "door",
    "window",
    "shelf",
    "other",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class SeatSlot(_Strict):
    """Dónde se sienta un alumno en una silla."""

    position: Point2
    facing_deg: float = 90.0


class RoomObject(_Strict):
    id: str = Field(min_length=1)
    type: ObjectType
    footprint: list[Point2] = Field(min_length=3)
    z_min: float = Field(default=0.0, ge=0)
    z_max: float = Field(gt=0)
    blocks_vision: bool = True
    seat_slot: SeatSlot | None = None
    # Lo rellenan los importadores (0..1); None = creado a mano.
    confidence: float | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def _check(self) -> "RoomObject":
        if self.z_max <= self.z_min:
            raise ValueError(f"{self.id}: z_max debe ser > z_min")
        if not Polygon(self.footprint).is_valid:
            raise ValueError(f"{self.id}: footprint no es un polígono válido")
        return self


class Person(_Strict):
    id: str = Field(min_length=1)
    role: Literal["student", "teacher"] = "student"
    position: Point2
    seat_id: str | None = None
    posture: Literal["seated", "standing"] = "seated"
    radius: float = Field(default=0.23, gt=0)
    height: float = Field(default=1.25, gt=0)


class Observer(_Strict):
    id: str = Field(min_length=1)
    position: Point2
    eye_height: float = Field(default=1.65, gt=0)
    facing_deg: float = 90.0
    fov_deg: float = Field(default=120.0, gt=0, le=360)
    max_distance: float = Field(default=15.0, gt=0)
    time_weight: float = Field(default=1.0, ge=0)


class AnalysisConfig(_Strict):
    grid_resolution: float = Field(default=0.10, ge=0.02, le=2)
    target_height: float = Field(default=0.75, ge=0)
    visible_threshold: float = Field(default=0.5, ge=0, le=1)


class Room25D(_Strict):
    version: Literal["1.0"] = "1.0"
    name: str
    units: Literal["m"] = "m"
    boundary: list[Point2] = Field(min_length=3, max_length=1000)
    objects: list[RoomObject] = Field(default=[], max_length=5000)
    people: list[Person] = Field(default=[], max_length=2000)
    observers: list[Observer] = Field(default=[], max_length=50)
    analysis_config: AnalysisConfig = AnalysisConfig()

    @model_validator(mode="after")
    def _check(self) -> "Room25D":
        boundary = Polygon(self.boundary)
        if not boundary.is_valid:
            raise ValueError("boundary no es un polígono válido")
        x0, y0, x1, y1 = boundary.bounds
        cells = (x1 - x0) * (y1 - y0) / self.analysis_config.grid_resolution**2
        if cells > MAX_GRID_CELLS:  # protege al servidor de análisis gigantes
            raise ValueError(
                f"la grilla tendría {cells:,.0f} celdas (máx. {MAX_GRID_CELLS:,}): "
                "aumenta grid_resolution"
            )
        if self.analysis_cost() > MAX_ANALYSIS_COST:
            raise ValueError(
                f"salón demasiado costoso de analizar ({self.analysis_cost():,.0f} > "
                f"{MAX_ANALYSIS_COST:,}): aumenta grid_resolution o reduce objetos/personas"
            )
        inside = boundary.buffer(1e-6)
        for obs in self.observers:
            if not inside.covers(Point(obs.position)):
                raise ValueError(f"{obs.id}: el observador está fuera del contorno")
        ids = [o.id for o in self.objects] + [p.id for p in self.people]
        ids += [o.id for o in self.observers]
        dupes = {i for i, n in Counter(ids).items() if n > 1}
        if dupes:
            raise ValueError(f"ids duplicados: {sorted(dupes)}")
        chairs = {o.id for o in self.objects if o.type == "chair"}
        for p in self.people:
            if p.seat_id is not None and p.seat_id not in chairs:
                raise ValueError(f"{p.id}: seat_id '{p.seat_id}' no es una silla existente")
        seated = [p.seat_id for p in self.people if p.seat_id]
        if len(seated) != len(set(seated)):
            raise ValueError("dos personas ocupan la misma silla")
        return self

    def analysis_cost(self) -> float:
        """Estimación del trabajo del motor: celdas × obstáculos × observadores."""
        x0, y0, x1, y1 = Polygon(self.boundary).bounds
        cells = (x1 - x0) * (y1 - y0) / self.analysis_config.grid_resolution**2
        obstacles = sum(o.blocks_vision for o in self.objects) + len(self.people)
        return cells * max(1, obstacles) * max(1, len(self.observers))
