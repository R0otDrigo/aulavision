# Arquitectura

AulaVision es un monorepo con dos piezas: un frontend React (Vite) que edita el salón y muestra
resultados, y un backend FastAPI sin base de datos que valida, analiza, importa y optimiza. Las
dos hablan un único contrato, `Room25D`, definido en Pydantic y exportado a TypeScript.

## Componentes

```mermaid
flowchart LR
    subgraph Navegador["Frontend (React + Vite, :5173)"]
        TB[components/<br/>Toolbar, Palette,<br/>PropertiesPanel, MetricsPanel]
        E2D[editor2d/<br/>Konva]
        HM[heatmap/<br/>colormap + capa]
        V3D[viewer3d/<br/>react-three-fiber]
        ST[store/<br/>Zustand + undo/redo<br/>+ analysisScheduler]
        API[api/client.ts<br/>+ types.ts generado]
        TB --> ST
        E2D --> ST
        E2D --> HM
        V3D --> ST
        ST --> API
        TB --> API
    end

    API -- "/api/*" --> PX[Proxy de Vite<br/>quita el prefijo /api]

    subgraph Servidor["Backend (FastAPI, :8000)"]
        R[api/routes.py]
        ENG[engine/<br/>analyze 2.5D, raycast3d]
        IMP[importers/<br/>mesh, roomplan]
        AN[analysis/<br/>seating, recommendations,<br/>optimizer, report]
        CORE[core/<br/>Room25D, AnalysisResult,<br/>OptimizeResult]
        STO[api/storage.py]
        R --> ENG
        R --> IMP
        R --> AN
        R --> STO
        AN --> ENG
        ENG -.-> CORE
        IMP -.-> CORE
        AN -.-> CORE
    end

    PX --> R
    STO --> FS[(backend/data/rooms/*.json)]
    R --> SMP[(samples/*.json)]
```

No hay CORS: el navegador solo conoce `http://localhost:5173` y Vite reenvía `/api/*` al backend
(destino configurable con `BACKEND_URL`, que usa `docker-compose.yml`). Ver decisión 5 de la
Fase 0 en [`DECISIONES.md`](DECISIONES.md).

## Módulos y responsabilidades

### Backend (`backend/app/`)

| Módulo | Responsabilidad |
|---|---|
| `main.py` | Crea la app FastAPI, monta el router y expone `/health`. |
| `api/routes.py` | Rutas HTTP. Traduce `KeyError` del almacenamiento a 404 y `ValueError` del importador a 422; limita las subidas a 200 MB (413). Las rutas "sin estado" (`/analyze`, `/optimize`, `/report`…) reciben el salón en el cuerpo, que es lo que usa el editor. |
| `api/storage.py` | Guarda cada salón como `data/rooms/<id>.json` con escritura atómica. Los ids se validan con `^[a-z0-9_-]{1,64}$` para evitar path traversal. Carpeta configurable con `AULAVISION_DATA`. |
| `core/room25d.py` | Contrato de entrada `Room25D` con validaciones (contorno válido, `z_max > z_min`, ids únicos, `seat_id` existente, máximo 1 M de celdas). |
| `core/analysis.py` | Contrato de salida `AnalysisResult`: grilla, zonas ciegas, alumnos, oclusores, resumen. |
| `core/optimization.py` | `Recommendation`, `Change`, `Variant`, `OptimizeResult`. |
| `engine/visibility.py` | Núcleo vectorizado: grilla, obstáculos, pasada por observador (Cyrus–Beck y cilindros con NumPy). |
| `engine/__init__.py` | `analyze(room) -> AnalysisResult`: combina observadores, calcula zonas ciegas, `per_student`, ranking de oclusores y resumen. |
| `engine/raycast3d.py` | Modo 3D con `open3d.t.geometry.RaycastingScene`. Hoy se usa en los tests de concordancia, no desde la API. |
| `importers/__init__.py` | `import_file(filename, data)`: despacho por extensión y límites. |
| `importers/mesh.py` | GLB/glTF/OBJ/PLY: muestreo, piso por RANSAC, alineación con las paredes, DBSCAN, clasificación por reglas. |
| `importers/roomplan.py` | JSON de `CapturedRoom` de RoomPlan → Room25D. |
| `analysis/seating.py` | `auto_seat`: un alumno en cada silla libre con `seat_slot`. |
| `analysis/recommendations.py` | Recomendaciones en español; la ganancia se mide re-analizando con el cambio. |
| `analysis/optimizer.py` | Prueba variantes (mover observador, punto de recorrido, mover el pupitre, tarima) con caché por observador y re-analiza las finalistas. |
| `analysis/report.py` | Reporte HTML autocontenido (SVG del plano, métricas, recomendaciones, variantes). Escapa todo texto del usuario. |
| `scripts/` | `make_samples.py`, `export_schema.py`, `make_synthetic_scan.py`. |

### Frontend (`frontend/src/`)

| Módulo | Responsabilidad |
|---|---|
| `App.tsx` | Disposición: barra superior, paleta, lienzo (2D o 3D), panel lateral. Carga `aula_estandar` al arrancar. El visor 3D se carga bajo demanda y tiene su propio `ErrorBoundary`. |
| `components/` | `Toolbar` (archivo, deshacer, optimizar, reporte, 2D/3D), `Palette` (herramientas y objetos), `PropertiesPanel`, `MetricsPanel` (resumen, alumnos en riesgo, oclusores, escenarios), `fileActions.ts` (llamadas al backend con aviso de error en la UI). |
| `editor2d/` | Lienzo Konva (`Editor2D.tsx`, `shapes.tsx`), geometría pura del salón (`geometry.ts`: mover, rotar, duplicar fila, sentar), acciones (`actions.ts`) y atajos (`keys.ts`). |
| `heatmap/` | Colormap rojo → amarillo → verde y capa de la grilla + zonas ciegas. |
| `viewer3d/` | Extrusión del Room25D, mapa de calor en 3D, cámara en los ojos del observador, GLB superpuesto. |
| `store/` | Estado global Zustand, historial de deshacer (100 pasos) y `analysisScheduler.ts`. Detalle en [`../frontend/src/store/README.md`](../frontend/src/store/README.md). |
| `api/` | `client.ts` (fetch a `/api`), `types.ts` y `room25d.schema.json` generados. |

## Secuencia: mover un alumno y ver el mapa actualizado

```mermaid
sequenceDiagram
    actor U as Usuario
    participant E as Editor2D (Konva)
    participant S as store (Zustand)
    participant Q as analysisScheduler
    participant B as FastAPI POST /analyze
    participant M as engine.analyze

    U->>E: arrastra el alumno y suelta
    E->>S: updateRoom(fn) (nuevo room inmutable + entrada de undo)
    S->>Q: room cambió
    Note over Q: debounce 300 ms<br/>(cambios seguidos reinician el temporizador)
    Q->>B: POST /api/analyze {Room25D} (AbortController)
    Note over Q: si llega otro cambio, aborta la<br/>petición anterior e ignora su respuesta
    B->>M: analyze(room)
    M-->>B: AnalysisResult
    B-->>Q: 200 JSON (33–38 ms medidos)
    Q->>S: analysis = resultado, analysisStatus = idle
    S-->>E: re-render: HeatmapLayer, alumnos en riesgo
    S-->>U: MetricsPanel actualizado
```

Si la petición falla, `analysisStatus` pasa a `error` y el panel de métricas muestra el mensaje
y un botón "Reintentar".

## Flujo de importación de un escaneo

```mermaid
flowchart TD
    F[Usuario: Importar escaneo] --> P[POST /api/import multipart]
    P --> L{tamaño > 200 MB?}
    L -- sí --> E413[413]
    L -- no --> X{extensión}
    X -- .glb .gltf .obj .ply --> MESH[importers/mesh.py]
    X -- .json --> RP[importers/roomplan.py]
    X -- .usdz u otra --> E422[ValueError → 422<br/>mensaje en español]
    MESH --> M1[Muestreo de puntos y voxel 2 cm]
    M1 --> M2[Eje vertical, piso por RANSAC → Z=0, techo]
    M2 --> M3[Alinear paredes con X/Y, contorno rectangular]
    M3 --> M4[DBSCAN + unión de fragmentos + re-división]
    M4 --> M5[Clasificación por reglas → confidence]
    RP --> R1[transform ARKit → planta X,-Z]
    R1 --> R2[Rotación por paredes, contorno convexo, mapeo de categorías]
    M5 --> O[Orientación: pizarra en y = 0]
    R2 --> V[Room25D validado]
    O --> V
    V --> UI[Editor: setRoom con reset;<br/>aviso para revisar y corregir]
```

El importador no crea personas ni observadores: eso lo hace el usuario en el editor. Detalles y
umbrales en la sección "Fase 2" de [`DECISIONES.md`](DECISIONES.md).

## Contrato Room25D y tipos TypeScript

`Room25D` (en `backend/app/core/room25d.py`) es un plano 2.5D: huellas 2D en planta más un rango
de alturas por objeto.

| Campo | Contenido |
|---|---|
| `version`, `name`, `units` | `"1.0"`, nombre libre, siempre `"m"` |
| `boundary` | Polígono del contorno del salón |
| `objects[]` | `id`, `type` (`student_desk`, `chair`, `teacher_desk`, `whiteboard`, `wall`, `column`, `door`, `window`, `shelf`, `other`), `footprint`, `z_min`, `z_max`, `blocks_vision`, `seat_slot` opcional (posición y orientación del asiento), `confidence` opcional (lo pone el importador) |
| `people[]` | `id`, `role` (`student`/`teacher`), `position`, `seat_id`, `posture`, `radius` (0,23 m), `height` (1,25 m) |
| `observers[]` | `id`, `position`, `eye_height` (1,65 m), `facing_deg`, `fov_deg` (120°), `max_distance` (15 m), `time_weight` |
| `analysis_config` | `grid_resolution` (0,10 m), `target_height` (0,75 m), `visible_threshold` (0,5) |

Todos los modelos usan `extra="forbid"`: un campo desconocido es un error.

Generación de tipos:

1. `backend/scripts/export_schema.py` exporta el JSON Schema de `Room25D`, `AnalysisResult`,
   `OptimizeResult` y `Recommendation` a `frontend/src/api/room25d.schema.json` (reescribe las
   tuplas `prefixItems` a la forma de draft-07 para que el generador las entienda).
2. `npm run types` (`json-schema-to-typescript`) genera `frontend/src/api/types.ts`.
3. `make types` hace ambos pasos.
4. `backend/tests/test_room25d.py::test_ts_schema_in_sync` falla si el esquema commiteado no
   coincide con los modelos ("corre `make types`"). El test compara el JSON Schema; que
   `types.ts` corresponda al esquema depende de haber corrido `make types` completo, y `tsc`
   en `make test` detecta los usos que dejen de compilar.

Para añadir un modelo compartido nuevo: agrégalo a `MODELS` en `export_schema.py` y corre
`make types`.

## Decisiones clave

Resumen; el registro completo está en [`DECISIONES.md`](DECISIONES.md) y el algoritmo en
[`ALGORITMO_VISIBILIDAD.md`](ALGORITMO_VISIBILIDAD.md).

- **Modelo 2.5D en lugar de malla 3D completa.** Huellas + alturas bastan para un salón y permiten
  un motor vectorizado de decenas de ms. El modo 3D con Open3D concuerda en 99,81–100 % de celdas.
- **Tipos TS desde el JSON Schema de Pydantic**, no desde OpenAPI, con test de sincronía.
- **Proxy de Vite en vez de CORS.**
- **Contrato estricto**: mejor fallar al importar que analizar algo sin sentido.
- **Persistencia en archivos JSON**, sin base de datos.
- **Open3D como extra opcional** y carga perezosa en el importador y en el modo 3D.
- **Atribución repartida de oclusores**: cada celda tapada por `k` obstáculos reparte su área
  entre ellos.
- **El optimizador re-analiza las variantes finalistas** con `analyze()` completo para dar
  cifras exactas; el cribado previo usa una caché por observador.
