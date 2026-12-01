"""Reporte HTML autocontenido (plano SVG con mapa de calor, métricas, recomendaciones y
variantes del optimizador). Todo texto que viene del usuario pasa por html.escape."""

import math
from datetime import datetime
from html import escape

from shapely.geometry import Polygon

from app.analysis.optimizer import optimize
from app.analysis.recommendations import recommendations
from app.core.analysis import AnalysisResult
from app.core.optimization import OptimizeResult, Recommendation
from app.core.room25d import Point2, Room25D
from app.engine import RISK_FRACTION, analyze

PX = 60  # px por metro
PAD = 12
CONE_R = 1.5  # m de radio del cono dibujado
OBJECT_FILL = {
    "student_desk": "#c9b79c",
    "chair": "#8d99ae",
    "teacher_desk": "#8b5e3c",
    "whiteboard": "#2b2d42",
    "column": "#555",
    "wall": "#555",
    "shelf": "#6b4f3a",
    "door": "#d4a373",
    "window": "#90caf9",
    "other": "#999",
}
SEVERITY = {"critical": "Crítico", "warning": "Aviso", "info": "Info"}


def e(x: object) -> str:
    return escape(str(x), quote=True)


def _color(v: float) -> str:
    return f"hsl({round(120 * v)},70%,45%)"  # 0 = rojo (no visible), 1 = verde


def plan_svg(room: Room25D, result: AnalysisResult) -> str:
    minx, miny, maxx, maxy = Polygon(room.boundary).bounds
    w, h = (maxx - minx) * PX + 2 * PAD, (maxy - miny) * PX + 2 * PAD

    def pt(p: Point2) -> str:
        return f"{PAD + (p[0] - minx) * PX:.1f},{PAD + (maxy - p[1]) * PX:.1f}"

    def poly(coords: list[Point2]) -> str:
        return " ".join(pt(p) for p in coords)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" '
        f'role="img" aria-label="Plano del salón con mapa de visibilidad">',
        '<defs><pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
        'patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="6" stroke="#b00020" '
        'stroke-width="1.5"/></pattern></defs>',
        f'<polygon points="{poly(room.boundary)}" fill="#fff" stroke="#222" stroke-width="3"/>',
    ]
    g = result.visibility_grid
    r = g.resolution
    for row, vals in enumerate(g.values):
        # Tramos horizontales de celdas con el mismo color (redondeado a décimas).
        col = 0
        while col < g.cols:
            v = vals[col]
            if v is None:
                col += 1
                continue
            q = round(v, 1)
            end = col + 1
            while end < g.cols and vals[end] is not None and round(vals[end] or 0, 1) == q:
                end += 1
            x0, y1 = g.origin[0] + col * r, g.origin[1] + (row + 1) * r
            out.append(
                f'<rect x="{PAD + (x0 - minx) * PX:.1f}" y="{PAD + (maxy - y1) * PX:.1f}" '
                f'width="{(end - col) * r * PX:.1f}" height="{r * PX:.1f}" '
                f'fill="{_color(q)}" fill-opacity="0.55"/>'
            )
            col = end
    for z in result.blind_zones:
        d = " ".join("M" + " L".join(pt(p) for p in ring) + "Z" for ring in [z.exterior, *z.holes])
        out.append(
            f'<path d="{d}" fill="url(#hatch)" fill-rule="evenodd" stroke="#b00020" '
            f'stroke-dasharray="4 3" stroke-width="1"><title>Zona ciega '
            f"{z.area_m2:.2f} m²</title></path>"
        )
    for o in room.objects:
        out.append(
            f'<polygon points="{poly(o.footprint)}" fill="{OBJECT_FILL.get(o.type, "#999")}" '
            f'fill-opacity="0.8" stroke="#333" stroke-width="0.5"><title>{e(o.id)} '
            f"({e(o.type)})</title></polygon>"
        )
    risk = {s.person_id for s in result.per_student if s.visible_fraction < RISK_FRACTION}
    for p in room.people:
        fill = "#d62828" if p.id in risk else "#1d4ed8" if p.role == "student" else "#111"
        cx, cy = pt(p.position).split(",")
        out.append(
            f'<circle cx="{cx}" cy="{cy}" r="{p.radius * PX:.1f}" fill="{fill}" '
            f'stroke="#fff" stroke-width="1"><title>{e(p.id)}</title></circle>'
        )
    for ob in room.observers:
        rad = min(CONE_R, ob.max_distance)
        n = 24
        start = ob.facing_deg - ob.fov_deg / 2
        arc = [
            (
                ob.position[0] + rad * math.cos(math.radians(start + ob.fov_deg * i / n)),
                ob.position[1] + rad * math.sin(math.radians(start + ob.fov_deg * i / n)),
            )
            for i in range(n + 1)
        ]
        cone = arc if ob.fov_deg >= 360 else [ob.position, *arc]
        cx, cy = pt(ob.position).split(",")
        out.append(
            f'<polygon points="{poly(cone)}" fill="#f59e0b" fill-opacity="0.18" '
            f'stroke="#f59e0b" stroke-width="1"/><circle cx="{cx}" cy="{cy}" r="7" '
            f'fill="#f59e0b" stroke="#111" stroke-width="1.5"><title>{e(ob.id)} '
            f"(peso {ob.time_weight:g})</title></circle>"
        )
    out.append("</svg>")
    return "".join(out)


CSS = """
:root{color-scheme:light}
body{font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;color:#1f2937;
background:#fff;margin:0 auto;max-width:1000px;padding:24px 16px}
h1{margin:0 0 4px;font-size:24px}h2{font-size:18px;margin:28px 0 8px;
border-bottom:1px solid #e5e7eb;padding-bottom:4px}
.muted{color:#6b7280}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
gap:8px}.card{border:1px solid #e5e7eb;border-radius:8px;padding:10px}
.card b{display:block;font-size:22px}svg{width:100%;height:auto;border:1px solid #e5e7eb}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:4px 6px;
border-bottom:1px solid #f0f0f0;vertical-align:top}th{background:#f9fafb}
.sev{display:inline-block;border-radius:4px;padding:0 6px;font-size:12px;color:#fff}
.critical{background:#b00020}.warning{background:#b45309}.info{background:#2563eb}
.legend span{display:inline-block;width:14px;height:10px;margin:0 4px 0 12px;vertical-align:middle}
button{font:inherit;padding:6px 14px;border-radius:6px;border:1px solid #1f2937;
background:#1f2937;color:#fff;cursor:pointer}
ol li,ul li{margin-bottom:6px}
.legend .hatch{background:repeating-linear-gradient(45deg,#b00020 0 2px,#fff 2px 5px)}
@media print{button,.noprint{display:none}body{padding:0;max-width:none}
h2,table,svg,li{break-inside:avoid}}
"""


def render_report(
    room: Room25D,
    result: AnalysisResult | None = None,
    recs: list[Recommendation] | None = None,
    opt: OptimizeResult | None = None,
    now: datetime | None = None,
) -> str:
    result = result or analyze(room)
    recs = recs if recs is not None else recommendations(room, result)
    opt = opt or optimize(room)
    s = result.summary
    date = (now or datetime.now()).strftime("%d/%m/%Y %H:%M")
    cards = [
        ("Área total", f"{s.total_area_m2:.1f} m²"),
        ("Zona sin supervisión", f"{s.unsupervised_area_m2:.1f} m²"),
        ("% sin supervisión", f"{s.unsupervised_fraction:.1%}"),
        ("Alumnos en riesgo", f"{s.students_at_risk} de {len(result.per_student)}"),
    ]
    risk = sorted(
        (v for v in result.per_student if v.visible_fraction < RISK_FRACTION),
        key=lambda v: v.visible_fraction,
    )
    risk_rows = "".join(
        f"<tr><td>{e(v.person_id)}</td><td>{e(v.desk_id or '—')}</td>"
        f"<td>{v.visible_fraction:.0%}</td><td>{e(', '.join(v.occluded_by[:4]) or '—')}</td></tr>"
        for v in risk
    )
    occ_rows = "".join(
        f"<tr><td>{i}</td><td>{e(o.id)}</td><td>{'persona' if o.kind == 'person' else 'objeto'}"
        f"</td><td>{o.blind_area_m2:.2f} m²</td></tr>"
        for i, o in enumerate(result.occluders_ranking[:10], 1)
    )
    rec_items = "".join(
        f'<li><span class="sev {e(r.severity)}">{SEVERITY[r.severity]}</span> {e(r.message)}'
        + (f" <b>(−{r.estimated_gain_m2:.1f} m²)</b>" if r.estimated_gain_m2 else "")
        + "</li>"
        for r in recs
    )
    var_items = "".join(
        f"<li><b>{e(v.description)}</b><br>Zona ciega: {opt.baseline.unsupervised_fraction:.1%}"
        f" → {v.summary.unsupervised_fraction:.1%} ({v.delta_unsupervised_m2:+.2f} m²); "
        f"alumnos en riesgo {v.delta_students_at_risk:+d}.<br>"
        f'<span class="muted">{e(v.explanation)}</span><ul>'
        + "".join(f"<li>{e(c.description)}</li>" for c in v.changes)
        + "</ul></li>"
        for v in opt.variants
    )
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reporte de supervisión: {e(room.name)}</title><style>{CSS}</style></head>
<body>
<p class="noprint"><button onclick="window.print()">Imprimir / guardar como PDF</button></p>
<h1>{e(room.name)}</h1>
<p class="muted">Reporte de supervisión AulaVision · {date}</p>
<div class="cards">{"".join(f'<div class="card">{k}<b>{v}</b></div>' for k, v in cards)}</div>
<h2>Plano y mapa de visibilidad</h2>
{plan_svg(room, result)}
<p class="legend muted">Visibilidad: <span style="background:{_color(1)}"></span>alta
<span style="background:{_color(0.5)}"></span>media <span style="background:{_color(0)}"></span>nula
<span class="hatch"></span>zona ciega
<span style="background:#d62828;border-radius:50%"></span>alumno en riesgo
<span style="background:#f59e0b;border-radius:50%"></span>profesor (cono = campo de visión)</p>
<h2>Alumnos en riesgo ({len(risk)})</h2>
{
        f"<table><tr><th>Alumno</th><th>Mesa</th><th>Visible</th><th>Lo tapan</th></tr>{risk_rows}"
        "</table>"
        if risk
        else "<p>Ningún alumno en riesgo.</p>"
    }
<h2>Ranking de oclusores</h2>
{
        f"<table><tr><th>#</th><th>Id</th><th>Tipo</th><th>Zona ciega que causa</th></tr>{occ_rows}"
        "</table>"
        if occ_rows
        else "<p>Nada tapa la vista.</p>"
    }
<h2>Recomendaciones</h2>
<ol>{rec_items}</ol>
<h2>Mejores variantes del optimizador</h2>
{f"<ol>{var_items}</ol>" if var_items else "<p>No se encontró ninguna variante que mejore.</p>"}
<p class="muted">{opt.evaluated} variantes evaluadas en {opt.compute_ms / 1000:.1f} s.</p>
</body></html>
"""
