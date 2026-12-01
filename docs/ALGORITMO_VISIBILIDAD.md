# Algoritmo de visibilidad

Código: `backend/app/engine/` (`visibility.py` = núcleo 2.5D, `__init__.py` = `analyze()` y
métricas, `raycast3d.py` = modo 3D). Tests: `backend/tests/test_engine.py`.

Convenciones: metros, origen (0,0) abajo a la izquierda, Z hacia arriba, ángulos en grados
(0° = +X, antihorario).

## 1. Idea

La pregunta es: ¿ve el profesor la superficie de cada punto del salón (a la altura de una mesa)?
Se discretiza el suelo en una grilla y, para cada observador y cada celda, se traza un rayo
desde el ojo hasta la celda y se comprueba si algún obstáculo lo corta.

```mermaid
flowchart LR
    A[Room25D] --> B[Grilla: centros de celda dentro del contorno]
    A --> C[Obstáculos: prismas convexos + cilindros + paredes]
    B --> D{Por observador}
    C --> D
    D --> E[FOV y distancia]
    E --> F[Rayo vs. cada obstáculo<br/>vectorizado sobre todas las celdas]
    F --> G[visible_i por celda + quién bloquea]
    G --> H[Combinar con time_weight]
    H --> I[visibility_grid, blind_zones,<br/>per_student, occluders_ranking, summary]
```

## 2. Pasos

### 2.1 Grilla
Caja envolvente del `boundary` dividida en celdas de `grid_resolution`. Cada celda se representa
por su **centro**: `origin + res·(col+0.5, row+0.5)`, fila 0 = y más baja. Si el centro está
fuera del contorno (borde incluido cuenta como dentro), la celda vale `None`.

### 2.2 Obstáculos
| Fuente | Forma 3D | Altura |
|---|---|---|
| `objects` con `blocks_vision=true` | prisma de la huella | `z_min..z_max` |
| `people` | cilindro analítico (centro, `radius`) | `0..height` |
| exterior de un contorno **no convexo** (`convex_hull − boundary`) | prisma "infinito" (id `boundary`) | `-1..100` |

Las huellas no convexas se descomponen con `shapely.constrained_delaunay_triangles` en
triángulos; el obstáculo bloquea si bloquea cualquiera de sus piezas (exacto: el prisma es la
unión de los prismas de los triángulos). Las paredes sintéticas hacen que en un salón en L no se
"vea a través de la esquina"; no aparecen en rankings.

### 2.3 Prueba rayo–obstáculo
Ojo `E = (ox, oy, eye_height)`, objetivo `T = (cx, cy, target_height)`. En planta el rayo es el
segmento `E→T`, parametrizado por `t ∈ [0,1]`; su altura es lineal: `z(t) = ez + t·(tz − ez)`.

1. Se calcula el intervalo `[t_in, t_out]` en que el segmento está dentro de la huella:
   - **Polígono convexo: Cyrus–Beck.** Para cada arista con normal exterior `n` y punto `p`:
     `num = n·(p − E)`, `den = n·(T − E)`. Si `den < 0` es candidato de entrada
     (`t_in = max(num/den)`), si `den > 0` de salida (`t_out = min(num/den)`); si `den = 0` y
     `num < 0` el segmento es paralelo y está fuera. Como `E` es fijo por observador, `num` es un
     vector por arista y `den` una matriz `celdas × aristas`: todo NumPy, sin bucles por celda.
   - **Cilindro:** intersección segmento–círculo (ecuación cuadrática, también vectorizada).
2. Hay corte si `t_in < t_out` (los rozamientos tangentes no cuentan).
3. Sobre la huella el rayo ocupa alturas `[min(z(t_in), z(t_out)), max(...)]`. Está
   **bloqueado** si ese intervalo se solapa (estrictamente) con `[z_min, z_max]`.

Perfil del rayo sobre un alumno sentado (caso del test `test_seated_student_shadow`):

```
 z
1.85 ●  ojo (profesor sobre tarima)
     | `-._
     |      `-._          rayo hacia la mesa de la fila 2 (d=1.6): z(1.23)=1.85-1.1·1.23/1.6=1.00 < 1.25 → BLOQUEADO
1.25 |        ┌───┐`-._   rayo hacia la fila 3 (d=2.4):  z(1.23)=1.85-1.1·1.23/2.4=1.29 > 1.25 → visible
     |        │alu│     `-._
0.75 |        │mno│   ▄▄▄▄▄▄▄`-▄▄▄▄▄▄▄
     |        │   │   mesa f2    mesa f3
  0  +--------┴───┴---------------------------> y
     0      0.77  1.23  1.4   1.85  2.3   2.75
```

Como el rayo baja, su punto más bajo sobre la huella está en la **salida** (`y_out = 1.23`).
Por semejanza de triángulos la sombra termina en `d* = y_out·(H − 0.75)/(H − 1.25)`:
H=1.85 → 2.255 m (tapa la fila 2, no la 3); H=1.65 → 2.77 m (tapa también la 3);
H=1.40 (sentado) → 5.33 m (todo el fondo).

### 2.4 Reglas de exclusión
- **FOV y alcance:** celda no visible si el ángulo horizontal respecto a `facing_deg` supera
  `fov/2` o si la distancia **horizontal** supera `max_distance`. La celda bajo el observador es
  visible.
- **Obstáculo que contiene al objetivo:** se ignora (la mesa sobre la que se mira, la silla, el
  propio cuerpo de un alumno si la celda cae en su huella). Se decide con el centro de la celda.
- **Obstáculo que contiene al observador:** se ignora (p. ej. una `Person` con rol `teacher`
  colocada donde está el `Observer`).
- **El alumno sentado NO se ignora respecto a su propia mesa.** Desde el frente no la tapa
  (está detrás de ella); desde el pasillo o desde atrás sí la tapa, y eso es real: el profesor no
  ve lo que hay sobre la mesa de un alumno que está entre él y la mesa. Ignorarlo inflaría la
  supervisión desde la espalda.
- Rango de alturas: un obstáculo cuyo `[z_min, z_max]` no toca `[target_height, eye_height]` se
  descarta sin calcular nada (las mesas de 0.75 m con `target_height=0.75` nunca bloquean).

### 2.5 Prefiltro espacial
En lugar de un STRtree (con ~100 obstáculos no compensa construirlo): (1) caja envolvente de
`E ∪ celdas candidatas` contra la caja del obstáculo; (2) por obstáculo, máscara vectorizada
"caja del segmento E→T ∩ caja del obstáculo"; Cyrus–Beck solo corre sobre esas celdas.

### 2.6 Combinación de observadores
`vis(celda) = Σ wᵢ·visibleᵢ / Σ wᵢ` con `wᵢ = time_weight`. Si `Σ wᵢ = 0` se usan pesos
iguales. Sin observadores, todo vale 0.

## 3. Salidas

- **`visibility_grid`**: la combinación anterior, redondeada a 4 decimales.
- **`blind_zones`**: celdas con `vis < visible_threshold`. Se agrupan en tramos horizontales
  por fila, se unen con `shapely.union_all` y se recortan con el contorno → polígonos con
  agujeros.
- **`occluders_ranking`** (atribución repartida): para cada observador y cada celda que tapan
  `k` obstáculos, cada uno recibe `wᵢ/k`. `blind_area_m2 = Σ · área_celda`. Propiedad: la suma
  del ranking es el área ponderada que pierde visibilidad (en el test de dos columnas coincide
  con el área ciega). Se descartó "solo cuenta si es el único bloqueador" porque una fila de
  alumnos que se tapan entre sí daría 0 a todos aunque juntos dejen medio salón ciego.
- **`per_student`**:
  - *Mesa del alumno*: la `student_desk` cuyo borde está a ≤ 1 m del asiento
    (`seat_slot.position` de su silla, o su `position`) y cuyo centroide está **delante** según
    `seat_slot.facing_deg` (producto escalar > 0); entre ellas, la más cercana. Hace falta la
    regla de "delante": en los samples la mesa de la fila de atrás está a 0.23 m del asiento y
    la propia a 0.22 m. Sin `seat_slot` no hay "delante" y se toma la más cercana. Sin mesa,
    se evalúa el círculo que ocupa el alumno.
  - `visible_fraction` = fracción de celdas de la mesa con `vis ≥ visible_threshold` (si la
    mesa es más pequeña que una celda, la celda más cercana a su centroide).
  - `occluded_by` = obstáculos con atribución > 0 sobre las celdas de la mesa, de mayor a menor.
- **`summary`**: área del contorno, área de `blind_zones`, alumnos con `visible_fraction < 0.5`,
  `compute_ms` medido con `perf_counter` sobre todo `analyze()`.

## 4. Complejidad

`O(V · Σₒ (Cₒ · mₒ))` con `V` observadores, `Cₒ` celdas que pasan el prefiltro del obstáculo
`o` y `mₒ` sus aristas (1 para cilindros). En el peor caso `O(V · C · Σ m)`; todo vectorizado,
así que el bucle Python es solo sobre obstáculos. Memoria: `O(N_obstáculos · C)` floats para
la atribución (120 × 8000 ≈ 7.7 MB en el benchmark).

## 5. Modo 3D (`raycast3d.visibility_3d`)

Extruye cada obstáculo a malla (prismas de las piezas convexas; cilindros como prismas de 32
lados), lo añade como geometría separada a `open3d.t.geometry.RaycastingScene` y lanza un rayo
por celda con dirección `T − E` (así `t_hit ∈ [0,1]`). Se usa `list_intersections` para tener
**todos** los impactos y poder aplicar las mismas exclusiones que en 2.5D (obstáculo que
contiene al objetivo o al observador). Impactos con `t ≤ 1e-6` o `t ≥ 1 − 1e-6` no cuentan.

Con una malla externa (`mesh=...`, p. ej. un escaneo) no hay identidad de obstáculos: cuenta
cualquier impacto estrictamente entre ojo y objetivo. Open3D es opcional (extra `[scan]`).

## 6. Mediciones (2026-12-01, Python 3.14, portátil de desarrollo)

| Caso | Tiempo `analyze()` |
|---|---|
| Benchmark: 10×8 m, 40 alumnos (+40 mesas, 40 sillas, 1 columna), 2 observadores, celda 10 cm (8000 celdas) | **≈ 58 ms** (límite: 2 s) |
| `aula_pequena` / `aula_estandar` / `aula_en_u` | ≈ 12 / 29 / 11 ms |

Concordancia 2.5D vs 3D (celdas del contorno con el mismo valor combinado, `atol 1e-3`):

| Salón | Concordancia |
|---|---|
| aula_pequena | **99.90 %** |
| aula_estandar | **99.81 %** |
| aula_en_u | **100.00 %** |
| benchmark 40 alumnos | **99.81 %** |

Las diferencias son rayos rasantes al borde de los cilindros (círculo exacto vs. polígono de 32
lados). Con la malla pasada como un único bloque (`visibility_3d(room, room_mesh(room))`, sin
exclusiones) la concordancia baja a 93–96 %: son las celdas sobre mesas y sillas, que el 3D
"ve tapadas" por el propio mueble. Por eso las exclusiones importan.
