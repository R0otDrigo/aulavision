"""Generador de salones por parámetros (filas × columnas de mesas).

Lo usa el modo "Desde video (asistido)": sin escáner, el usuario mira el video, cuenta filas y
columnas, estima las medidas y el sistema arma el Room25D para corregirlo en el editor.
"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.core.room25d import Observer, Person, Room25D, RoomObject, SeatSlot

CHAIR = 0.4  # lado de la silla (m)
CHAIR_GAP = 0.02  # hueco entre el borde trasero de la mesa y la silla


class LayoutParams(BaseModel):
    name: str = Field(default="Salón desde video", min_length=1, max_length=100)
    width: float = Field(default=7.0, ge=2, le=30, description="ancho (pared de la pizarra), m")
    length: float = Field(default=8.0, ge=2, le=30, description="largo (frente → fondo), m")
    rows: int = Field(default=5, ge=1, le=20)
    columns: int = Field(default=3, ge=1, le=10, description="columnas de mesas")
    seats_per_desk: Literal[1, 2] = 2
    desk_depth: float = Field(default=0.5, ge=0.3, le=1.0)
    row_pitch: float = Field(default=1.0, ge=0.8, le=2.5, description="de una fila a la siguiente")
    front_gap: float = Field(default=1.8, ge=0.5, le=6, description="pizarra → primera fila")
    # Izquierda/derecha = mirando hacia la pizarra.
    teacher_desk: Literal["left", "right", "center", "none"] = "left"
    door: Literal["front_left", "front_right", "back_left", "back_right", "none"] = "front_right"
    fill_students: bool = True

    @property
    def desk_width(self) -> float:
        return 0.6 * self.seats_per_desk

    @property
    def row_depth(self) -> float:
        """Mesa + hueco + silla."""
        return self.desk_depth + CHAIR_GAP + CHAIR

    @model_validator(mode="after")
    def _fits(self) -> "LayoutParams":
        if self.row_pitch < self.row_depth:
            raise ValueError(
                f"row_pitch < {self.row_depth:.2f} m: las sillas chocarían con la fila de atrás"
            )
        depth = self.front_gap + (self.rows - 1) * self.row_pitch + self.row_depth
        if depth > self.length:
            raise ValueError(
                f"{self.rows} filas necesitan {depth:.2f} m de largo y el salón mide "
                f"{self.length} m: reduce filas, row_pitch o front_gap"
            )
        if self.columns * self.desk_width + (self.columns + 1) * 0.3 > self.width:
            raise ValueError(
                f"{self.columns} columnas de {self.desk_width:.1f} m no caben en {self.width} m "
                "con pasillos de al menos 0.3 m"
            )
        return self


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(round(x, 3), round(y, 3)) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def generate_layout(p: LayoutParams) -> Room25D:
    """Pizarra en y=0 (frente), alumnos mirando a 270°, profesor al frente mirando a 90°."""
    objects: list[RoomObject] = []
    people: list[Person] = []
    aisle = (p.width - p.columns * p.desk_width) / (p.columns + 1)
    n = 0
    for r in range(p.rows):
        yd = p.front_gap + r * p.row_pitch
        for c in range(p.columns):
            x0 = aisle + c * (p.desk_width + aisle)
            d = len(objects) // (1 + p.seats_per_desk) + 1
            objects.append(
                RoomObject(
                    id=f"desk_{d:02d}",
                    type="student_desk",
                    footprint=_rect(x0, yd, x0 + p.desk_width, yd + p.desk_depth),
                    z_max=0.75,
                )
            )
            for s in range(p.seats_per_desk):
                n += 1
                cy = round(yd + p.desk_depth + CHAIR_GAP + CHAIR / 2, 3)
                cx = round(x0 + 0.3 + 0.6 * s, 3)
                chair_id = f"chair_{n:02d}"
                objects.append(
                    RoomObject(
                        id=chair_id,
                        type="chair",
                        footprint=_rect(
                            cx - CHAIR / 2, cy - CHAIR / 2, cx + CHAIR / 2, cy + CHAIR / 2
                        ),
                        z_max=0.85,
                        seat_slot=SeatSlot(position=(cx, cy), facing_deg=270),
                    )
                )
                if p.fill_students:
                    people.append(Person(id=f"st_{n:02d}", position=(cx, cy), seat_id=chair_id))

    w, length = p.width, p.length
    wb = min(4.0, w * 0.6)
    objects.append(
        RoomObject(
            id="whiteboard",
            type="whiteboard",
            footprint=_rect((w - wb) / 2, 0, (w + wb) / 2, 0.05),
            z_min=0.9,
            z_max=2.1,
        )
    )
    # Izquierda/derecha mirando hacia la pizarra (como quien graba desde el fondo): la pizarra
    # está en y=0, así que la izquierda del que la mira es x alto.
    td_x = {"left": w - 1.5, "right": 0.3, "center": (w - 1.2) / 2}.get(p.teacher_desk)
    if td_x is not None:
        td_y = min(0.4, p.front_gap - 0.9)
        if td_y > 0:
            objects.append(
                RoomObject(
                    id="teacher_desk",
                    type="teacher_desk",
                    footprint=_rect(td_x, td_y, td_x + 1.2, td_y + 0.6),
                    z_max=0.76,
                )
            )
    if p.door != "none":
        y0 = 0.1 if p.door.startswith("front") else length - 1.0
        x0, x1 = (w - 0.05, w) if p.door.endswith("left") else (0, 0.05)
        objects.append(
            RoomObject(
                id="door",
                type="door",
                footprint=_rect(x0, y0, x1, y0 + 0.9),
                z_max=2.1,
                blocks_vision=False,
            )
        )
    # Si el pupitre ocupa el centro, el profesor se para a un costado.
    ox = w / 2 if p.teacher_desk != "center" else w / 2 + 1.0
    observer = Observer(
        id="teacher_front", position=(round(ox, 3), round(min(0.8, p.front_gap / 2), 3))
    )
    return Room25D(
        name=p.name,
        boundary=_rect(0, 0, w, length),
        objects=objects,
        people=people,
        observers=[observer],
    )
