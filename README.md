<div align="center">

# AulaVision

Mapa de las zonas de un salón de clase que el profesor no alcanza a ver.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-vectorizado-013243?logo=numpy&logoColor=white)
![Open3D](https://img.shields.io/badge/Open3D-0.20-1A1A1A)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-7-3178C6?logo=typescript&logoColor=white)
![Three.js](https://img.shields.io/badge/Three.js-r3f-000000?logo=threedotjs&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-4-06B6D4?logo=tailwindcss&logoColor=white)

![Editor 2D con el mapa de calor del aula estándar](docs/img/editor-2d.png)

</div>

AulaVision parte del plano de un salón, dibujado a mano, importado de un escaneo 3D o armado a
partir de un video, y calcula qué partes quedan fuera de la vista del profesor. Los alumnos
sentados, los muebles y las columnas tapan la línea de visión; el campo de visión hace el resto.
El resultado es un mapa de calor, la lista de alumnos que el profesor casi no ve, los objetos que
más estorban y propuestas concretas para mejorar la supervisión.

Todo corre en local con un solo comando y sin servicios de pago.

## Qué hace

- Editor 2D para dibujar el contorno, colocar mesas, sillas, pizarra, columnas y puertas, rotarlas,
  duplicar filas y sentar alumnos con un clic.
- Uno o varios puntos de observación del profesor, cada uno con su dirección, campo de visión,
  altura de los ojos y porcentaje del tiempo que pasa ahí.
- Mapa de visibilidad que se recalcula mientras arrastras cosas (unos 30 ms en un aula de 30
  alumnos).
- Visor 3D del salón y vista en primera persona desde los ojos del profesor.
- Importación de escaneos de Polycam (GLB, OBJ, PLY) y del JSON de Apple RoomPlan.
- Modo asistido para quien no tiene escáner: se mira un video del salón en el navegador y se
  genera la distribución por filas y columnas.
- Optimizador que prueba otras posiciones del profesor y del pupitre, puntos de recorrido y una
  tarima, y devuelve las tres mejores variantes con la explicación numérica.
- Reporte HTML listo para imprimir o guardar como PDF.

## Capturas

| Optimizador aplicado | Salón generado desde un video |
|---|---|
| ![Aula estándar tras optimizar](docs/img/optimizado.png) | ![Aula estimada a partir de un video de celular](docs/img/aula-video.png) |
| Visor 3D | Vista desde los ojos del profesor |
| ![Visor 3D](docs/img/visor-3d.png) | ![Vista del profesor](docs/img/vista-profesor.png) |

El reporte incluye el plano con el mapa de calor, las métricas, los alumnos en riesgo, el ranking
de oclusores, recomendaciones y las variantes del optimizador:

![Reporte HTML](docs/img/reporte.png)

## Cómo funciona

El salón se describe con un formato propio, `Room25D`: la huella 2D de cada objeto más su altura
mínima y máxima, los alumnos como cilindros y los observadores con su cono de visión. Para cada
celda de una grilla de 10 cm, el motor traza el rayo desde los ojos del profesor hasta la altura
de las mesas (0,75 m) y comprueba, para todas las celdas a la vez con NumPy, si algún obstáculo lo
corta a una altura que lo bloquee. Con varios observadores, la visibilidad de cada celda es el
promedio ponderado por el tiempo que el profesor pasa en cada punto.

Un modo de raycasting 3D con Open3D sobre la malla del salón sirve para validar el cálculo 2.5D.
Los detalles, con diagramas y la geometría de los casos de prueba, están en
[`docs/ALGORITMO_VISIBILIDAD.md`](docs/ALGORITMO_VISIBILIDAD.md).

## Rendimiento medido

| Medición | Resultado |
|---|---|
| Salón de 10×8 m, 40 alumnos, celda de 10 cm, 2 observadores | ≈ 58 ms |
| Aula estándar (8×6 m, 30 alumnos) | ≈ 30 ms |
| `POST /analyze` a través de la API | 33 a 38 ms |
| Coincidencia 2.5D frente a raycasting 3D (aula pequeña / estándar / en U) | 99,90 % / 99,81 % / 100 % |
| Importación del GLB sintético | 45 de 45 objetos bien clasificados, ~1 s |
| Importación del PLY sintético | 45 de 45, ~0,3 s |
| Optimizador en el aula estándar | zona ciega de 77,8 % a 49,7 %, ~2 s |
| Optimizador en el aula pequeña / en U | 67,5 % a 22,1 % / 40,6 % a 4,3 % |

Medido en un portátil sin GPU con Python 3.14.

## Instalación

Hace falta Python 3.11 o superior, Node 20 o superior y `make`.

```bash
git clone https://github.com/R0otDrigo/aulavision.git
cd aulavision
make install
make dev
```

La aplicación queda en <http://localhost:5173> y la documentación interactiva de la API en
<http://localhost:8000/docs>. El navegador solo habla con el puerto 5173: Vite reenvía `/api/*` al
backend. Si el puerto 8000 está ocupado, usa `make dev BACKEND_PORT=8010`.

`make install` también instala Open3D, que ocupa varios cientos de MB. Solo lo usan el importador
de escaneos y el modo 3D; el editor y el análisis funcionan sin él.

Existe un `docker-compose.yml` (`docker compose up`), pero todavía no se ha probado.

### Comandos

```bash
make test      # pytest del backend, tsc y vitest del frontend
make lint      # ruff, ruff format --check, mypy y oxlint
make check     # lint + test
make types     # regenera los tipos TypeScript desde los modelos Pydantic
make samples   # regenera los salones de ejemplo
```

## Uso rápido

1. En "Cargar ejemplo…" elige `aula_estandar`. El mapa muestra en verde lo que el profesor ve y en
   rojo lo que no.
2. Arrastra un alumno o una silla y mira cómo cambia el mapa y el panel de métricas.
3. Pulsa "Optimizar" para aplicar la mejor variante (Ctrl+Z la deshace) y "Reporte" para abrir el
   informe.
4. Cambia a "3D" y usa "Ver desde los ojos del profesor".

Para un salón propio hay tres caminos: dibujarlo, importar un escaneo con "Importar escaneo" o,
sin escáner, grabar un recorrido con el celular y usar "Desde video". La guía completa está en
[`docs/MANUAL_USUARIO.md`](docs/MANUAL_USUARIO.md).

## API

Todas las rutas trabajan con JSON salvo `/import` (multipart) y `/report` (HTML). Desde el
navegador llevan el prefijo `/api`.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado del servicio |
| GET | `/samples`, `/samples/{name}` | Salones de ejemplo |
| GET, POST | `/rooms` | Listar y crear salones guardados |
| GET, PUT | `/rooms/{id}` | Leer y reemplazar un salón |
| POST | `/analyze`, `/rooms/{id}/analyze` | Mapa de visibilidad, zonas ciegas, alumnos en riesgo y oclusores |
| POST | `/auto-seat`, `/rooms/{id}/auto-seat` | Sienta un alumno en cada silla libre |
| POST | `/import` | Escaneo GLB, OBJ, PLY o RoomPlan JSON convertido a `Room25D`, con `confidence` por objeto |
| POST | `/layout` | Salón generado por medidas, filas y columnas (modo "Desde video") |
| POST | `/optimize`, `/rooms/{id}/optimize` | Variantes que reducen la zona ciega |
| POST | `/recommendations` | Recomendaciones en español |
| POST, GET | `/report`, `/rooms/{id}/report` | Reporte HTML |

Los salones guardados van a `backend/data/rooms/` (configurable con `AULAVISION_DATA`).

## Estructura

```
backend/
  app/core/        contratos Pydantic: Room25D, AnalysisResult, OptimizeResult
  app/engine/      motor de visibilidad 2.5D (NumPy) y modo 3D (Open3D)
  app/importers/   GLB, glTF, OBJ, PLY y RoomPlan JSON
  app/analysis/    recomendaciones, optimizador, reporte y generador de distribuciones
  app/api/         rutas FastAPI y persistencia en JSON
  tests/
frontend/src/
  editor2d/        editor Konva
  heatmap/         capa del mapa de calor
  viewer3d/        visor react-three-fiber
  store/           estado con Zustand, deshacer y análisis con debounce
  api/             cliente HTTP y tipos generados del contrato
samples/           aula_pequena, aula_estandar, aula_en_u, aula_video y un escaneo sintético
docs/
```

Todo el sistema usa metros, con el origen (0,0) en la esquina inferior izquierda, Z hacia arriba
y ángulos en grados (0° en +X, sentido antihorario). El contrato vive en
`backend/app/core/room25d.py` y los tipos TypeScript se generan desde ahí; un test falla si se
desincronizan.

## Limitaciones conocidas

- USDZ no está soportado; de RoomPlan se importa el JSON del `CapturedRoom`.
- En mallas y nubes de puntos el contorno sale siempre rectangular y las ventanas no se detectan.
  Una silla metida debajo de una mesa queda fusionada con ella.
- La orientación de los objetos de RoomPlan se dedujo de la documentación y aún no se ha
  comprobado con un iPhone.
- El escaneo que se superpone en el visor 3D no se alinea con el plano automáticamente.
- En aulas llenas el porcentaje no supervisado sale alto. Se mide a la altura de las mesas, y la
  mesa que un alumno sentado tapa cuenta como no supervisada.
- El optimizador tiende a proponer esquinas y a dedicar la mitad del tiempo a un punto de
  recorrido. Conviene leer sus propuestas como alternativas para comparar.
- El modo "Desde video" es asistido. Se probó fotogrametría con COLMAP sobre un video de celular y,
  sin GPU y con paredes blancas sin textura, no salió una reconstrucción usable.
- Los escenarios del editor se pierden al recargar la página.
- Para proteger el servidor se rechazan salones cuyo análisis sería desproporcionado; el
  optimizador y el reporte tienen un límite más estricto.

Las decisiones de diseño y sus motivos están en [`docs/DECISIONES.md`](docs/DECISIONES.md).

## Privacidad

AulaVision trabaja con salones vacíos y personas virtuales. No procesa imágenes de personas ni
datos personales. El video del modo asistido se reproduce en el navegador y nunca se sube al
servidor.

## Documentación

- [Manual de usuario](docs/MANUAL_USUARIO.md)
- [Arquitectura](docs/ARQUITECTURA.md)
- [Algoritmo de visibilidad](docs/ALGORITMO_VISIBILIDAD.md)
- [Registro de decisiones](docs/DECISIONES.md)
- [Guion de demo de 3 minutos](docs/DEMO.md)
