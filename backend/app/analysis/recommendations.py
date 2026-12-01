"""Recomendaciones accionables en español a partir de un AnalysisResult.

Las mejoras estimadas se miden re-analizando el salón con el cambio sugerido.
"""

from shapely.geometry import Polygon

from app.analysis.optimizer import Context, Evaluator, best_move, best_walk
from app.core.analysis import AnalysisResult
from app.core.optimization import Recommendation
from app.core.room25d import Room25D
from app.engine import RISK_FRACTION, analyze

MAX_STUDENTS = 8  # alumnos en riesgo listados uno a uno
MOVE_CANDIDATES = 80
WALK_CANDIDATES = 40
MIN_ZONE_M2 = 0.5
MIN_OCCLUDER_M2 = 0.1
FIXED_TYPES = {"column", "wall", "whiteboard", "window", "door"}
TYPE_NAMES = {
    "column": "La columna",
    "shelf": "La estantería",
    "teacher_desk": "El pupitre del profesor",
    "whiteboard": "La pizarra",
    "wall": "El muro",
    "other": "El objeto",
}


def _pct(x: float) -> str:
    return f"{x:.0%}".replace("%", " %")


def _names(ids: list[str]) -> str:
    return ids[0] if len(ids) == 1 else ", ".join(ids[:-1]) + " y " + ids[-1]


def recommendations(room: Room25D, result: AnalysisResult) -> list[Recommendation]:
    s = result.summary
    if not room.observers:
        return [
            Recommendation(
                kind="observer",
                severity="critical",
                message="No hay ningún punto del profesor: agrega al menos un observador "
                "para poder medir la supervisión.",
            )
        ]
    recs: list[Recommendation] = []
    if s.unsupervised_fraction > 0.1:
        recs.append(
            Recommendation(
                kind="summary",
                severity="critical" if s.unsupervised_fraction > 0.3 else "warning",
                message=f"El {_pct(s.unsupervised_fraction)} del salón "
                f"({s.unsupervised_area_m2:.1f} m²) queda sin supervisión y hay "
                f"{s.students_at_risk} alumno(s) en riesgo.",
            )
        )

    ctx = Context.build(room)
    ev = Evaluator(room)
    main = ctx.main
    move = best_move(ctx, ev, MOVE_CANDIDATES)
    moved: AnalysisResult | None = None
    if move and move.point:
        moved = analyze(move.room)
        gain = s.unsupervised_area_m2 - moved.summary.unsupervised_area_m2
        if gain > 0.05:
            recs.append(
                Recommendation(
                    kind="observer",
                    severity="warning",
                    target_ids=[main.id],
                    estimated_gain_m2=round(gain, 2),
                    message=f"Mueve el punto del profesor '{main.id}' de "
                    f"({main.position[0]:.2f}, {main.position[1]:.2f}) a "
                    f"({move.point[0]:.2f}, {move.point[1]:.2f}) ({ctx.where(move.point)}), "
                    f"mirando a los alumnos: la zona ciega baja de "
                    f"{_pct(s.unsupervised_fraction)} a "
                    f"{_pct(moved.summary.unsupervised_fraction)} (−{gain:.1f} m²) y los alumnos "
                    f"en riesgo pasan de {s.students_at_risk} a {moved.summary.students_at_risk}.",
                )
            )
        else:
            moved = None

    after = {v.person_id: v.visible_fraction for v in moved.per_student} if moved else {}
    risk = sorted(
        (v for v in result.per_student if v.visible_fraction < RISK_FRACTION),
        key=lambda v: v.visible_fraction,
    )
    for v in risk[:MAX_STUDENTS]:
        desk = f" (mesa {v.desk_id})" if v.desk_id else ""
        msg = f"El alumno {v.person_id}{desk} solo es visible en un {_pct(v.visible_fraction)}"
        blockers = [b for b in v.occluded_by if b != v.person_id][:2]
        msg += f": lo tapan {_names(blockers)}." if blockers else "."
        new = after.get(v.person_id, v.visible_fraction)
        if move and move.point and new > v.visible_fraction + 0.05:
            msg += (
                f" Con el profesor en ({move.point[0]:.2f}, {move.point[1]:.2f}) pasaría a "
                f"{_pct(new)}."
            )
        else:
            msg += " Cambia esa fila de sitio o agrega un punto de recorrido cerca."
        recs.append(
            Recommendation(
                kind="student_at_risk",
                severity="critical" if v.visible_fraction < 0.25 else "warning",
                target_ids=[v.person_id, *([v.desk_id] if v.desk_id else []), *blockers],
                message=msg,
            )
        )
    if len(risk) > MAX_STUDENTS:
        recs.append(
            Recommendation(
                kind="student_at_risk",
                severity="info",
                target_ids=[v.person_id for v in risk[MAX_STUDENTS:]],
                message=f"Hay {len(risk) - MAX_STUDENTS} alumnos más con visibilidad menor "
                f"al {_pct(RISK_FRACTION)}.",
            )
        )

    objs = {o.id: o for o in room.objects}
    for occ in result.occluders_ranking:
        o = objs.get(occ.id)
        if o is None or o.type in {"chair", "student_desk"} or occ.blind_area_m2 < MIN_OCCLUDER_M2:
            continue
        name = f"{TYPE_NAMES.get(o.type, 'El objeto')} '{o.id}'"
        msg = f"{name} genera {occ.blind_area_m2:.1f} m² de zona ciega."
        obj_gain: float | None = None
        if o.type in FIXED_TYPES:
            msg += " No se puede mover: agrega un punto de recorrido al otro lado."
        else:
            clear = room.model_copy(
                update={
                    "objects": [
                        x.model_copy(update={"blocks_vision": False}) if x.id == o.id else x
                        for x in room.objects
                    ]
                }
            )
            obj_gain = round(
                s.unsupervised_area_m2 - analyze(clear).summary.unsupervised_area_m2, 2
            )
            msg += f" Si se baja o se lleva contra una pared se recuperan hasta {obj_gain:.1f} m²."
        recs.append(
            Recommendation(
                kind="occluder",
                severity="warning" if occ.blind_area_m2 >= 1.0 else "info",
                target_ids=[o.id],
                estimated_gain_m2=obj_gain,
                message=msg,
            )
        )
        if sum(r.kind == "occluder" for r in recs) >= 3:
            break

    zones = sorted(result.blind_zones, key=lambda z: -z.area_m2)
    for z in [z for z in zones if z.area_m2 >= MIN_ZONE_M2][:2]:
        c = Polygon(z.exterior).representative_point()
        zc = (c.x, c.y)
        walk = best_walk(ctx, ev, WALK_CANDIDATES, room, zc, near=zc)
        if walk is None or walk.point is None:
            continue
        res = analyze(walk.room)
        gain = s.unsupervised_area_m2 - res.summary.unsupervised_area_m2
        if gain <= 0.05:
            continue
        walk_obs = walk.room.observers[-1]
        recs.append(
            Recommendation(
                kind="walk_point",
                severity="warning",
                target_ids=[walk_obs.id],
                estimated_gain_m2=round(gain, 2),
                message=f"Agrega un punto de recorrido en ({walk.point[0]:.2f}, "
                f"{walk.point[1]:.2f}) ({ctx.where(walk.point)}) con el "
                f"{_pct(walk_obs.time_weight / sum(o.time_weight for o in walk.room.observers))} "
                f"del tiempo, mirando hacia la zona ciega de {z.area_m2:.1f} m² "
                f"({ctx.where(zc)}): la zona ciega baja de {_pct(s.unsupervised_fraction)} a "
                f"{_pct(res.summary.unsupervised_fraction)} (−{gain:.1f} m²).",
            )
        )

    if not recs or (s.unsupervised_fraction <= 0.1 and s.students_at_risk == 0):
        recs.insert(
            0,
            Recommendation(
                kind="ok",
                severity="info",
                message=f"Buena supervisión: solo el {_pct(s.unsupervised_fraction)} del salón "
                "queda sin ver y ningún alumno está en riesgo.",
            ),
        )
    return recs
