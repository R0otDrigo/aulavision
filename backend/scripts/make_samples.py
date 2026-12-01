"""Genera los salones de ejemplo en samples/*.json. Uso: python -m scripts.make_samples"""

import json
from pathlib import Path

from app.analysis.layout import LayoutParams, generate_layout
from app.core.room25d import Observer, Person, Room25D, RoomObject, SeatSlot

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    r = lambda v: round(v, 3)  # noqa: E731
    return [(r(x0), r(y0)), (r(x1), r(y0)), (r(x1), r(y1)), (r(x0), r(y1))]


def seat(n: int, desk_rect, chair_center, facing: float):
    """Mesa + silla + alumno sentado. Devuelve (objetos, persona)."""
    cx, cy = round(chair_center[0], 3), round(chair_center[1], 3)
    desk = RoomObject(id=f"desk_{n:02d}", type="student_desk", footprint=desk_rect, z_max=0.75)
    chair = RoomObject(
        id=f"chair_{n:02d}",
        type="chair",
        footprint=rect(cx - 0.2, cy - 0.2, cx + 0.2, cy + 0.2),
        z_max=0.85,
        seat_slot=SeatSlot(position=(cx, cy), facing_deg=facing),
    )
    student = Person(id=f"st_{n:02d}", position=(cx, cy), seat_id=chair.id)
    return [desk, chair], student


def rows_room(name, w, h, cols_x, rows_y, extra, observers) -> Room25D:
    """Filas mirando al frente (y=0). rows_y = borde frontal de cada fila de mesas."""
    objects, people, n = list(extra), [], 0
    for yd in rows_y:
        for x in cols_x:
            n += 1
            objs, st = seat(n, rect(x - 0.3, yd, x + 0.3, yd + 0.45), (x, yd + 0.67), 270)
            objects += objs
            people.append(st)
    return Room25D(
        name=name, boundary=rect(0, 0, w, h), objects=objects, people=people, observers=observers
    )


def aula_pequena() -> Room25D:
    return rows_room(
        "Aula pequeña",
        5,
        4,
        cols_x=[0.9, 1.97, 3.03, 4.1],
        rows_y=[1.2, 2.1, 3.0],
        extra=[
            RoomObject(
                id="whiteboard",
                type="whiteboard",
                footprint=rect(1, 0, 4, 0.05),
                z_min=0.9,
                z_max=2.1,
            ),
            RoomObject(
                id="teacher_desk",
                type="teacher_desk",
                footprint=rect(3.6, 0.25, 4.6, 0.85),
                z_max=0.76,
            ),
            RoomObject(
                id="door",
                type="door",
                footprint=rect(4.95, 0.2, 5, 1.1),
                z_max=2.1,
                blocks_vision=False,
            ),
        ],
        observers=[Observer(id="teacher_front", position=(2.5, 0.6), facing_deg=90)],
    )


def aula_estandar() -> Room25D:
    return rows_room(
        "Aula estándar",
        8,
        6,
        cols_x=[round(0.9 + i * 1.24, 2) for i in range(6)],
        rows_y=[1.4, 2.3, 3.2, 4.1, 5.0],
        extra=[
            RoomObject(
                id="whiteboard",
                type="whiteboard",
                footprint=rect(1.5, 0, 6.5, 0.05),
                z_min=0.9,
                z_max=2.1,
            ),
            RoomObject(
                id="teacher_desk",
                type="teacher_desk",
                footprint=rect(5.8, 0.3, 7.2, 1.0),
                z_max=0.76,
            ),
            RoomObject(id="column", type="column", footprint=rect(7.7, 3.0, 8, 3.3), z_max=3.0),
            RoomObject(
                id="door",
                type="door",
                footprint=rect(7.0, 5.95, 7.9, 6),
                z_max=2.1,
                blocks_vision=False,
            ),
            RoomObject(
                id="window_1",
                type="window",
                footprint=rect(0, 2, 0.05, 4),
                z_min=1.0,
                z_max=2.2,
                blocks_vision=False,
            ),
        ],
        observers=[
            Observer(id="teacher_front", position=(4, 0.8), facing_deg=90, time_weight=0.7),
            Observer(id="teacher_aisle", position=(0.25, 3.5), facing_deg=0, time_weight=0.3),
        ],
    )


def aula_en_u() -> Room25D:
    objects, people, n = [], [], 0
    for y in [2.0, 2.75, 3.5, 4.25]:  # brazo izquierdo (miran a +X) y derecho (miran a -X)
        n += 1
        o, p = seat(n, rect(0.7, y - 0.3, 1.15, y + 0.3), (0.45, y), 0)
        objects += o
        people.append(p)
        n += 1
        o, p = seat(n, rect(6.85, y - 0.3, 7.3, y + 0.3), (7.55, y), 180)
        objects += o
        people.append(p)
    for x in [1.9, 2.6, 3.3, 4.0, 4.7, 5.4, 6.1]:  # fondo (miran a -Y)
        n += 1
        o, p = seat(n, rect(x - 0.3, 4.85, x + 0.3, 5.3), (x, 5.52), 270)
        objects += o
        people.append(p)
    objects += [
        RoomObject(
            id="whiteboard", type="whiteboard", footprint=rect(2, 0, 6, 0.05), z_min=0.9, z_max=2.1
        ),
        RoomObject(
            id="teacher_desk", type="teacher_desk", footprint=rect(5.5, 0.3, 6.9, 0.9), z_max=0.76
        ),
    ]
    return Room25D(
        name="Aula en U",
        boundary=rect(0, 0, 8, 6),
        objects=objects,
        people=people,
        observers=[Observer(id="teacher_front", position=(4, 1.0), facing_deg=90)],
    )


def aula_video() -> Room25D:
    """Estimada a ojo desde un video de celular de un aula real (sin escáner): 3 columnas de
    mesas dobles × 6 filas, puerta adelante a la derecha. Medidas supuestas, no medidas."""
    params = LayoutParams(
        name="Aula desde video (estimada)",
        width=6.5,
        length=8.5,
        rows=6,
        columns=3,
        teacher_desk="left",
        door="front_right",
    )
    return generate_layout(params)


ROOMS = {
    "aula_pequena": aula_pequena,
    "aula_estandar": aula_estandar,
    "aula_en_u": aula_en_u,
    "aula_video": aula_video,
}

if __name__ == "__main__":
    SAMPLES.mkdir(exist_ok=True)
    for fname, build in ROOMS.items():
        room = build()
        (SAMPLES / f"{fname}.json").write_text(
            json.dumps(room.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n"
        )
        print(f"{fname}: {len(room.objects)} objetos, {len(room.people)} alumnos")
