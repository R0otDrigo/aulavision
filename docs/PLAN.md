# Plan de trabajo

Dependencias entre módulos (→ = "lo necesita antes"):

```
contrato Room25D ──┬──> motor ──┬──> API ──┬──> análisis (optimizador, reporte)
   (Fase 0)        │            │          │
                   ├──> editor 2D (con datos simulados hasta que exista la API)
                   ├──> importadores (Fase 2, solo dependen del contrato)
                   └──> visor 3D     (Fase 3, solo depende del contrato)
Pruebas de punta a punta al cierre de cada fase; documentación en la Fase 5.
```

## Fase 0 – Esqueleto ✅
| Tarea | Módulo | Estado |
|---|---|---|
| Monorepo, Makefile, docker-compose, `.gitignore` | infraestructura | ✅ |
| `backend/app/core/room25d.py` (Pydantic v2, validaciones) | contrato | ✅ |
| JSON Schema → `frontend/src/api/types.ts` (`make types`) + test de sincronía | contrato | ✅ |
| 3 salones de ejemplo (`samples/`) generados por script y validados | contrato | ✅ |
| FastAPI vacío (`/health`) + Vite/React/TS/Tailwind con proxy `/api` | infraestructura | ✅ |
| `make test` y `make lint` en verde | pruebas | ✅ |

## Fase 1 – MVP sin escaneo ✅
- **Motor** `backend/app/engine/`: rasterizado del contorno, test por obstáculo vectorizado
  (NumPy), prefiltro por bounding box (se descartó STRtree, ver ALGORITMO_VISIBILIDAD.md), combinación por pesos, `blind_zones`, `per_student`, `occluders_ranking`,
  `summary`. Tests de la especificación + benchmark medido (10×8 m, 40 alumnos, 0,10 m, < 2 s).
  Doc: `docs/ALGORITMO_VISIBILIDAD.md`.
- **API**: CRUD `/rooms` (archivos JSON en `data/rooms/`), `/rooms/{id}/analyze`,
  `/rooms/{id}/auto-seat`, tests con httpx.
- **Editor 2D**: Konva + Zustand: contorno, paleta, mover/rotar, snap, duplicar filas, alumnos
  con clic en silla, observador con cono arrastrable, capa de calor + zonas ciegas + tooltip,
  recálculo con debounce.
- Aceptación: cargar `samples/aula_estandar.json`, mover un alumno → mapa actualizado < 2 s.

## Fase 2 – Importación ✅
- **Importadores**: RoomPlan JSON (USDZ quedó fuera, ver DECISIONES Fase 2); malla genérica (RANSAC piso, alineación, DBSCAN, OBB,
  heurísticas). GLB sintético generado con trimesh. `POST /import` con `confidence`.
- Aceptación: GLB sintético ≥ 90 % de objetos bien clasificados.

## Fase 3 – 3D y múltiples observadores ✅
- **Visor 3D**: extrusión del Room25D, GLB superpuesto, vista desde los ojos del profesor.
- **Motor**: modo 3D con Open3D `RaycastingScene`; test de concordancia ≥ 95 % con el 2.5D.

## Fase 4 – Análisis y reporte ✅
- **Análisis**: métricas, ranking, optimizador (posición del pupitre, puntos de recorrido),
  `/optimize` (top 3), `/report` (HTML).
- Aceptación: el optimizador reduce la zona ciega del aula estándar y explica por qué.

## Fase 5 – Pulido ✅
- **Docs**: README con capturas, `ARQUITECTURA.md`, `MANUAL_USUARIO.md`, guion de demo de 3 min.

## Resultado medido por fase
| Fase | Criterio | Medido |
|---|---|---|
| 1 | mapa actualizado < 2 s tras mover un alumno | `/analyze` 33–38 ms + debounce 300 ms |
| 2 | GLB sintético ≥ 90 % bien clasificado | 100 % (45/45) |
| 3 | 2.5D vs 3D ≥ 95 % de celdas | 99,90 % / 99,81 % / 100 % |
| 4 | el optimizador reduce la zona ciega del aula estándar | 77,8 % → 49,7 % |
