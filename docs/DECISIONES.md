# Registro de decisiones

Formato: fecha · decisión · por qué.

## 2026-12-01 · Fase 0

1. **Python 3.14 en local, `requires-python >= 3.11`.** Es el único intérprete instalado en la
   máquina de desarrollo; el código apunta a 3.11+ (ruff `target-version = py311`, mypy 3.11).
   La imagen Docker usa 3.12.
2. **Open3D como extra opcional (`pip install -e 'backend[scan]'`).** Pesa cientos de MB y
   solo lo usan el importador (Fase 2) y el raycasting 3D (Fase 3). Comprobado que existe
   wheel para 3.14 (open3d 0.20.0).
3. **`make dev` es el comando principal; `docker compose up` es alternativo.** Docker no está
   instalado en la máquina de desarrollo, así que `docker-compose.yml` no está probado todavía.
4. **Tipos TS generados desde el JSON Schema de Pydantic** (`json-schema-to-typescript`), no
   desde OpenAPI: el contrato existe antes que los endpoints. `make types` regenera;
   un test de pytest falla si el esquema commiteado no coincide con el modelo.
   Las tuplas `prefixItems` (2020-12) se reescriben a la forma `items: [...]` de draft-07 porque
   el generador no las entiende (salían como `unknown`).
5. **Proxy de Vite `/api` → backend** en vez de CORS: una sola URL en el navegador y nada
   que configurar. En Docker el destino se cambia con `BACKEND_URL`.
6. **oxlint en lugar de ESLint.** Es el linter que trae la plantilla actual de Vite, compatible
   con las reglas de ESLint y mucho más rápido. `make lint` lo ejecuta junto con ruff y mypy;
   `tsc` corre en `make test`.
7. **Contrato estricto (`extra="forbid"`) con validaciones**: contorno válido, `z_max > z_min`,
   ids únicos entre objetos/personas/observadores, `seat_id` apunta a una silla existente y una
   silla no tiene dos personas. Mejor fallar al importar que dar un análisis sin sentido.
8. **Campo `confidence` opcional en `RoomObject`** (0..1, `null` = creado a mano), añadido ya
   para que el importador (Fase 2) no cambie el contrato.
9. **`role` de persona: `student | teacher`; ángulos en grados, 0° = +X, antihorario.** Los
   samples ponen la pizarra en `y = 0` y el profesor mirando a 90° (+Y); los alumnos miran a 270°.
10. **Los samples se generan con `backend/scripts/make_samples.py`** (`make samples`) y un test
    verifica que el JSON commiteado coincide con el generador, que no hay muebles solapados y
    que todo está dentro del contorno.

## 2026-12-01 · Fase 2 · Importador de escaneos

1. **API única `app.importers.import_file(filename, data) -> Room25D`**, despacho por extensión.
   Todo error de contenido es `ValueError` en español. El nombre del archivo solo da la extensión
   y el título; nunca se abre ni se escribe una ruta tomada del archivo. Límites: 200 MB,
   5 M vértices, 10 M caras, 100 k nodos de escena, 5000 elementos RoomPlan; los `.gltf` con
   buffers/imágenes externos (URI no `data:`) se rechazan.
2. **USDZ no soportado** (ValueError pidiendo el JSON del CapturedRoom o un GLB/OBJ). Leerlo exige
   `usd-core` (~28 MB) y no hay un USDZ real de RoomPlan para validar la jerarquía de prims.
3. **RoomPlan JSON**: `transform` column-major en ARKit (Y arriba) → planta `(X, -Z)`, altura
   `Y - piso` (piso = base más baja de las paredes). Rotación: media circular módulo 90° de la
   dirección de las paredes, ponderada por largo. Contorno = envolvente convexa de las paredes
   (un salón en L queda relleno; pendiente usar `floors[].polygonCorners`). Las paredes, puertas y
   ventanas (sin grosor en RoomPlan) se engrosan 10 cm **hacia dentro** para que todo quede
   dentro del contorno. Mapeo: table → student_desk (teacher_desk si lado ≥ 1 m o área ≥ 0.8 m²),
   chair → chair, storage → shelf, openings → door (paso, no bloquea), resto → other.
   Supuesto sin verificar con un iPhone: **+Z local del objeto es su frente** (facing de la silla).
   `confidence`: high 0.9, medium 0.6, low 0.3. RoomPlan no conoce pizarras ni columnas.
4. **Malla/nube (GLB/glTF/OBJ/PLY)**: 600 k puntos muestreados sobre la malla (normales de cara) o
   la nube tal cual (normales con Open3D), voxel 2 cm. Eje vertical: glTF = Y por especificación;
   OBJ/PLY = eje con más normales alineadas (piso+techo), signo por dónde están los muebles.
   Piso por RANSAC → Z=0; techo = percentil 99.5 de Z. Paredes → X/Y por media circular del
   ángulo (×4) de las normales horizontales. **Contorno rectangular** a partir de los planos de
   pared (salones no rectangulares quedan como su rectángulo). Se quitan piso, techo y una banda de
   3 cm junto a cada pared.
5. **Clusters**: DBSCAN `eps = 5 cm, min_points = 4`; luego se **unen los fragmentos que se
   superponen en planta** (patas que quedaron sueltas de su cubierta en nubes poco densas). Si un
   cluster encaja mal (score < 0.9) se reintenta con `eps/2` y se acepta la división si todas las
   partes encajan mejor: así se separan sillas pegadas a mesas (probado con hueco 0).
   Limitación: una silla metida *debajo* de la mesa se superpone en planta y queda fusionada.
6. **Clasificación por reglas** (largo, ancho, z_max, z_min) con encaje lineal fuera de rango;
   `confidence` = producto de encajes; < 0.4 → `other` (0.3). Puerta y pizarra solo si están a
   < 10 cm de una pared; ambas, la columna y el estante se "pegan" a la pared. Ventanas no se
   distinguen en mallas (sin hueco detectable): no se generan. Sillas: `seat_slot` en el centro,
   facing alejándose del respaldo (puntos altos); si no se nota, hacia la mesa más cercana.
7. **Orientación canónica**: si hay pizarra, el salón se rota en múltiplos de 90° para dejarla en
   `y = 0` (misma convención que los samples). No se crean `people` ni `observers`.
8. **Escaneo sintético** (`python -m scripts.make_synthetic_scan`): aula 8×6×3 m con 20 mesas,
   20 sillas con patas y respaldo, pupitre, pizarra, columna, puerta y estante; GLB Y-arriba rotado
   23°, PLY Z-arriba rotado 61° con ruido de 5 mm (200 k puntos, 2.3 MB), `ground_truth.json` y
   `roomplan_example.json`. Medido: 100 % de 45 objetos emparejados (IoU ≥ 0.5, tipo correcto)
   en GLB (~0.8 s) y PLY (~0.3 s); RoomPlan 100 % de lo que RoomPlan puede detectar.

## 2026-12-01 · Fase 1 · Motor y API

1. **Contrato de salida `AnalysisResult`** (`backend/app/core/analysis.py`) definido antes de
   escribir el motor y el editor, para desarrollarlos en paralelo; los tipos TS salen del mismo esquema.
2. **Rutas sin estado `POST /analyze`, `/auto-seat`, `/optimize`, `/report`** además de las de
   `/rooms/{id}`: el editor analiza lo que hay en pantalla sin guardar en cada movimiento.
3. **Persistencia en archivos JSON** (`backend/data/rooms/`, escritura atómica, ids `[a-z0-9_-]`).
4. **Motor**: Cyrus–Beck vectorizado por obstáculo; huellas no convexas triangulizadas; prefiltro
   por bounding box en vez de STRtree (≈100 obstáculos, no compensa). El alumno sentado cuenta
   como obstáculo de su propia mesa; la parte exterior de un contorno no convexo es una pared
   infinita. Detalle en `ALGORITMO_VISIBILIDAD.md`.
5. **Ranking de oclusores**: si k obstáculos bloquean el mismo rayo, cada uno recibe 1/k de la
   culpa (ponderada por time_weight).
6. **Límites anti-DoS en el contrato**: ≤ 1 M celdas de grilla, ≤ 5000 objetos, ≤ 2000 personas,
   ≤ 50 observadores; `/import` ≤ 200 MB.
7. **Editor**: colocar alumnos con un modo "Sentar alumno" (el clic normal selecciona); el store se
   actualiza al soltar (dragend) para que el arrastre sea fluido; recálculo con debounce de 300 ms
   y AbortController.

## 2026-12-01 · Fase 3 · 3D

1. **Modo 3D con Open3D `RaycastingScene`** (`engine/raycast3d.py`) contra la extrusión del
   Room25D o una malla dada. Se usa para validar el 2.5D (concordancia ≥ 99,8 %); no está expuesto
   en la API porque el 2.5D es más rápido y equivalente en los samples.
2. **Visor r3f**: una sola conversión de ejes mundo (x, y, z) → three (x, z, −y); el fov horizontal
   del observador se convierte a vertical y se limita a 150°.
3. El escaneo GLB superpuesto se coloca sin registro (se supone en metros, Y arriba y alineado).

## 2026-12-01 · Fase 4 · Análisis

1. **Optimizador** con caché de visibilidad por observador; variantes: mover al profesor, punto de
   recorrido (20/35/50 % del tiempo), mover el pupitre, tarima (+0,2 m) y combinaciones. Las finalistas
   se recalculan con `analyze()` completo. "Optimizar" en el editor aplica la mejor (Ctrl+Z deshace).
2. **Reporte HTML autocontenido** (SVG generado en Python, CSS de impresión para PDF) en vez de una
   librería de PDF: cero dependencias nuevas. Todo texto del usuario pasa por `html.escape`.

## 2026-12-01 · Fase 5 · Arreglos de QA

1. **Tope de costo en el contrato** (`Room25D.analysis_cost()` = celdas × obstáculos ×
   observadores ≤ 20 M) y tope más estricto (3 M) en `/optimize`, `/recommendations` y `/report`,
   que re-analizan cientos de veces. Cierra el DoS por CPU y acota la matriz de culpas del motor
   (≤ 160 MB). `grid_resolution` en [0,02, 2] m; NaN/inf rechazados (`allow_inf_nan=False`).
2. **Observadores dentro del contorno** (validación): fuera de él el motor no tiene paredes en
   salones convexos y "veía" a través de ellas.
3. **Errores 422 sin `input`**: el handler propio no reenvía el cuerpo (NaN → 500 y eco de cuerpos
   enormes).
4. **`/import` es `def`**: Open3D es CPU y bloqueaba el event loop de todo el servidor.
5. Docker instala el extra `scan` y guarda los salones en un volumen.
6. **Etiquetas**: las fases se desarrollaron en paralelo, así que las etiquetas marcan el primer
   commit en que cada criterio de aceptación se cumple (fase 2 antes que fase 1 en el historial).

## 2026-12-01 · Escaneo desde video

1. **Se probó fotogrametría (SfM con `pycolmap` 4.2.1, CPU) sobre un video real de celular**
   (WhatsApp, 480×854, 43 s) y no sirvió: 3 fotogramas/s + emparejamiento secuencial → 3 de 85
   registrados; 10 fotogramas/s con ventana de 25 → 10 fragmentos, el mayor con 90 imágenes y
   1.292 puntos; exhaustivo a 4 fotogramas/s → 3 fragmentos (máx. 748 puntos). Paredes y mesas
   blancas sin textura, desenfoque de movimiento y compresión. La reconstrucción densa (MVS) de
   COLMAP exige CUDA. Tras dos fallos, se simplificó (regla del proyecto).
2. **Modo "Desde video (asistido)"**: el video se reproduce y se muestrea en el navegador (no se
   sube: privacidad) y el usuario indica medidas, filas, columnas, mesas dobles/individuales,
   pupitre y puerta. `POST /layout` (`app/analysis/layout.py`) genera el Room25D y valida que todo
   quepa. Izquierda/derecha se entienden mirando hacia la pizarra (como quien graba desde el fondo).
3. **`samples/aula_video.json`**: el aula del video de prueba, estimada a ojo (6,5 × 8,5 m, 3
   columnas de mesas dobles × 6 filas, puerta adelante a la derecha). Medidas supuestas: no hay
   escala en un video monocular. El video no se versiona.
4. Pendiente si se quiere automatizar: profundidad monocular métrica (p. ej. Depth Anything V2
   metric) + detección de mesas/sillas en fotogramas; requiere PyTorch y validar con aulas reales.
