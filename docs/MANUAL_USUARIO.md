# Manual de usuario

Guía para docentes y coordinación. Explica cómo representar un salón, colocar alumnos y puntos
desde donde mira el profesor, y leer qué zonas quedan sin supervisar.

Para arrancar la aplicación ver el [README](../README.md) (`make install` y `make dev`); luego
abre <http://localhost:5173>.

## 1. La pantalla

- **Barra superior:** nombre del salón, Nuevo, Cargar ejemplo, Abrir guardado, Guardar,
  Exportar/Importar JSON, Importar escaneo, Deshacer/Rehacer, Optimizar, Reporte y el selector
  2D / 3D.
- **Paleta (izquierda, solo en 2D):** herramientas, objetos para añadir, acciones sobre la
  selección y opciones de vista.
- **Lienzo (centro):** el plano del salón, visto desde arriba. La pizarra suele estar abajo.
- **Panel derecho:** propiedades del elemento seleccionado y, debajo, las métricas del análisis.

El análisis se recalcula solo cada vez que cambias algo (unos 0,3 s después del último cambio).
No hay botón de "calcular".

## 2. Cargar un ejemplo

Al abrir la aplicación ya aparece el **aula estándar** (30 alumnos, dos puntos del profesor).
Para cambiar de ejemplo usa **Cargar ejemplo…**:

| Ejemplo | Contenido |
|---|---|
| `aula_pequena` | 5×4 m, 12 alumnos, un punto del profesor al frente |
| `aula_estandar` | 8×6 m, 30 alumnos, profesor al frente (70 % del tiempo) y en el pasillo (30 %) |
| `aula_en_u` | 8×6 m, 15 alumnos en U, un punto del profesor |

Cargar un ejemplo reemplaza el salón actual y borra el historial de deshacer.

## 3. Dibujar un salón

1. Pulsa **Nuevo**: aparece un salón vacío de 8×6 m.
2. En la paleta elige **Dibujar contorno**.
3. Haz clic en cada esquina del salón. Para cerrar: doble clic, **Enter** o clic sobre el
   primer vértice. **Esc** cancela el dibujo.
4. Pon el nombre del salón en el campo de texto de la barra superior.

Consejo: activa **Snap** (0,05 o 0,10 m) en la sección *Vista* de la paleta para que los
vértices y objetos caigan en una cuadrícula. La grilla del fondo tiene líneas cada 0,5 m (las
más marcadas cada metro).

## 4. Añadir y editar objetos

En la sección **Añadir** de la paleta hay un botón por tipo: Mesa alumno, Silla, Escritorio
docente, Pizarra, Muro, Columna, Puerta, Ventana, Estante, Otro y Observador. Cada objeto nuevo
aparece en el centro del salón, ya seleccionado.

- **Mover:** con la herramienta *Seleccionar / mover*, arrastra el objeto, o usa las flechas
  del teclado (Shift + flecha mueve 10 veces más).
- **Rotar:** arrastra la manija de giro que aparece al seleccionar un único objeto (se ajusta a
  múltiplos de 45°), o usa los botones ⟲ 90°, ⟳ 90° y ⟲ 15° del panel de propiedades.
- **Alturas:** en el panel de propiedades cambia *z mín* y *z máx*. Un objeto solo tapa la vista
  si su altura cruza la línea entre los ojos del profesor y la superficie de las mesas.
- **Bloquea la visión:** desmárcalo para objetos que no tapan (las puertas y ventanas ya vienen
  sin marcar).
- **Seleccionar varios:** Shift + clic.
- **Duplicar:** Ctrl+D o botón *Duplicar*.
- **Borrar:** Supr o Retroceso, o botón *Borrar*. Si borras una silla, el alumno sentado en ella
  se borra también.

### Filas de mesas

1. Selecciona una mesa o una silla de la fila.
2. Pulsa **Seleccionar fila**: se seleccionan todas las mesas y sillas a la misma altura.
3. Pulsa **Duplicar fila**: se crea una copia de la fila justo detrás (más lejos de la pizarra).

Repite para crear todas las filas.

## 5. Sentar alumnos

- **Uno a uno:** elige la herramienta **Sentar alumno** y haz clic en una silla libre (las
  sillas libres se marcan con borde verde). **Esc** para salir.
- **Todos a la vez:** botón **Sentar a todos**. Sienta un alumno en cada silla libre.

Al seleccionar un alumno puedes cambiar su postura (sentado / de pie) y su altura (por defecto
1,25 m, que corresponde a la cabeza de un alumno sentado). También se puede arrastrar.

## 6. Colocar observadores (el profesor)

Un **observador** es un punto desde donde mira el profesor. Se dibuja como un círculo amarillo
con un cono que muestra su campo de visión.

- Pulsa **Observador** en la paleta y arrástralo a su sitio.
- Para orientarlo, arrastra la **manija blanca** del cono.
- En el panel de propiedades ajusta:
  - **Altura ojos** (1,65 m por defecto, de pie). Sobre una tarima, súbela.
  - **FOV**: ancho del campo de visión (120° por defecto).
  - **Orientación**: hacia dónde mira, en grados (90° = hacia el fondo del salón en los ejemplos).
  - **Distancia máx.**: más allá de esta distancia no cuenta como supervisado.
  - **Peso temporal**: qué parte del tiempo pasa el profesor en ese punto. Si tienes un punto al
    frente con peso 0,7 y otro en el pasillo con 0,3, el resultado combina ambos en esa
    proporción.

Sin ningún observador todo el salón sale como no supervisado.

## 7. Leer el mapa de calor

Con **Mapa de calor** activado (sección *Vista* de la paleta) el suelo se colorea:

- **Verde:** el profesor ve esa zona todo el tiempo.
- **Amarillo:** la ve aproximadamente la mitad del tiempo.
- **Rojo:** no la ve nunca.

Las **zonas ciegas** (contorno marcado) son las que el profesor ve menos de la mitad del tiempo.
Al pasar el ratón por el plano se muestra la posición y el porcentaje de visibilidad de ese
punto. La visibilidad se mide a la altura de las mesas (0,75 m): la pregunta es "¿ve el profesor
lo que hay sobre esta mesa?".

## 8. Panel de métricas

- **No supervisado:** porcentaje del área del salón que es zona ciega.
- **Área ciega:** metros cuadrados ciegos sobre el total.
- **Alumnos en riesgo:** alumnos cuya mesa se ve en menos del 50 %. Se marcan en el plano.
- **Tiempo de cálculo** del último análisis.
- **Alumnos en riesgo (lista):** de peor a mejor. Pasa el ratón para resaltar su mesa; clic para
  seleccionarla.
- **Principales oclusores:** los cinco alumnos u objetos que más área tapan, con los m² que
  tapan. Si varios tapan la misma zona, el área se reparte entre ellos.

Si el análisis falla aparece el mensaje de error y un botón **Reintentar**.

## 9. Escenarios

Sirven para comparar distribuciones.

1. Con un análisis en pantalla, escribe un nombre en *Escenarios* y pulsa **Guardar escenario**.
2. Cambia el salón (mueve al profesor, cambia filas…) y guarda otro escenario.
3. La tabla compara porcentaje no supervisado, m² y alumnos en riesgo.

Los escenarios guardan solo las cifras, no el salón, y **se pierden al recargar la página**.
Para conservar un salón usa **Guardar** (en el servidor) o **Exportar JSON** (en tu equipo).

## 10. Optimizar

El botón **Optimizar** prueba cientos de variantes del salón: mover al profesor, añadir un
punto de recorrido con parte del tiempo, mover el escritorio docente o subir al profesor a una
tarima de 20 cm. Tarda unos segundos.

La mejor variante se **aplica directamente** y un aviso indica qué cambió y cómo baja la zona
ciega. Si no te convence, **Ctrl+Z** la deshace.

Ten en cuenta que el optimizador solo mira la visibilidad: suele proponer el escritorio en una
esquina y que el profesor pase la mitad del tiempo en un punto de recorrido. Úsalo como
punto de partida para comparar, no como una orden.

## 11. Reporte

**Reporte** abre en otra pestaña un informe HTML con el plano y el mapa de calor, las métricas,
los alumnos en riesgo, el ranking de oclusores, recomendaciones en texto y las mejores
variantes del optimizador. Se puede imprimir o guardar desde el navegador. Si el navegador
bloquea la pestaña, permite las ventanas emergentes para `localhost`.

## 12. Importar un escaneo

Escanea el **salón vacío** (sin personas). Formatos aceptados:

| Origen | Formato | Notas |
|---|---|---|
| Polycam u otra app de escaneo | `.glb` / `.gltf` / `.obj` | Malla. `.gltf` debe llevar los datos embebidos. |
| Polycam (nube de puntos) | `.ply` | |
| RoomPlan (iPhone/iPad con LiDAR) | `.json` del `CapturedRoom` | El `.usdz` **no** está soportado. |

Pasos:

1. Pulsa **Importar escaneo** y elige el archivo (máximo 200 MB).
2. El salón detectado reemplaza al actual. Cada objeto trae una *confianza* calculada por el
   importador.
3. **Revisa y corrige**:
   - Borra objetos que no existen y añade los que faltan.
   - Cambia el tipo creando el objeto correcto si se clasificó mal (por ejemplo, un estante
     detectado como "Otro").
   - En mallas (GLB/OBJ/PLY) el contorno siempre es un rectángulo: si el salón tiene otra
     forma, redibújalo con *Dibujar contorno*.
   - En mallas no se detectan ventanas; en RoomPlan no hay pizarras ni columnas. Añádelas a mano.
   - Una silla metida bajo una mesa puede salir fusionada con ella.
4. El escaneo no trae alumnos ni profesor: siéntalos (sección 5) y coloca observadores
   (sección 6).
5. Pulsa **Guardar** o **Exportar JSON**.

Si el archivo no se puede leer, aparece un aviso rojo con el motivo.

Para probar sin escanear hay ejemplos sintéticos en `samples/scans/` (`aula_sintetica.glb`,
`aula_sintetica.ply`, `roomplan_example.json`).

### 12 bis. Sin escáner: salón desde un video

Si no tienes una app de escaneo 3D (Polycam, RoomPlan), graba con el celular un recorrido del
salón **vacío** (sin personas), de preferencia desde el fondo mirando a la pizarra y luego por los
lados.

1. Pulsa **Desde video** en la barra superior y elige el video. Se reproduce en tu navegador y
   aparecen 8 fotogramas de referencia; el video **no se sube** al servidor.
2. Mirando el video, completa: ancho (pared de la pizarra) y largo del salón, número de filas y de
   columnas de mesas, si las mesas son individuales o dobles, la distancia entre filas, la
   distancia de la pizarra a la primera fila, dónde está el pupitre y dónde la puerta.
   Izquierda/derecha se entienden **mirando hacia la pizarra**. Para estimar medidas: una mesa
   doble mide ~1,2 m; cuenta baldosas si conoces su tamaño.
3. **Generar salón**. Si algo no cabe (demasiadas filas para el largo, etc.) verás el motivo.
4. Corrige en el editor lo que no coincida (mesas que faltan, la pizarra, ventanas) y guarda.

El ejemplo `aula_video` es un salón armado así a partir de un video real.

## 13. Vista 3D y "ojos del profesor"

Pulsa **3D** en la barra superior. El salón se muestra extruido; arrastra para girar la cámara y
usa la rueda para acercar.

En el panel del visor:

- **Mapa de calor** y **A la altura de evaluación**: muestra la visibilidad en el suelo o a la
  altura de las mesas.
- **Observador** + **Ver desde los ojos del profesor**: coloca la cámara en los ojos del
  observador elegido, con su campo de visión (limitado a un máximo si es muy ancho). **Volver a
  la órbita** regresa a la vista libre.
- **Inclinación hacia abajo**: inclina la mirada del profesor (0–45°).
- **Escaneo 3D** / **Cargar GLB local** / **Opacidad del escaneo**: superpone un GLB para
  compararlo con el plano. El GLB no se alinea automáticamente: se asume que está en metros,
  con Y arriba y con el mismo origen que el plano, así que puede verse desplazado o girado.

El editor (paleta y atajos) solo funciona en la vista 2D.

## 14. Guardar y abrir

- **Guardar:** guarda el salón en el servidor. La primera vez crea un id; las siguientes
  sobrescribe el mismo.
- **Abrir guardado…:** lista los salones guardados en el servidor.
- **Exportar JSON / Importar JSON:** descarga o carga el salón como archivo en tu equipo.

## 15. Atajos de teclado (vista 2D)

| Atajo | Acción |
|---|---|
| Ctrl+Z (⌘Z) | Deshacer |
| Ctrl+Y o Ctrl+Shift+Z | Rehacer |
| Ctrl+D | Duplicar la selección |
| Supr / Retroceso | Borrar la selección |
| Flechas | Mover la selección (paso del snap, o 0,05 m sin snap) |
| Shift + flechas | Mover 10 veces más |
| Enter | Cerrar el contorno que se está dibujando |
| Esc | Cancelar el contorno; si no, volver a *Seleccionar*; si no, deseleccionar |
| Shift + clic | Añadir o quitar de la selección |
| Rueda del ratón | Zoom |
| Arrastrar el fondo | Desplazar el plano |

El botón **Encuadrar** (abajo a la izquierda del lienzo) vuelve a encuadrar el salón.
Los atajos no actúan mientras escribes en un campo de texto.

## 16. Preguntas frecuentes

**¿Qué significa "no supervisado"?**
Es la parte del suelo del salón donde el profesor, combinando todos sus puntos según el tiempo
que pasa en cada uno, ve la superficie de las mesas (a 0,75 m de altura) menos de la mitad del
tiempo. Se calcula trazando una línea desde los ojos del profesor a cada punto de una cuadrícula
de 10 cm y comprobando si algo la corta, o si el punto queda fuera de su campo de visión o de su
distancia máxima.

**¿Por qué el porcentaje es tan alto?**
Porque se mide a la altura de las mesas. Un alumno sentado (cabeza a 1,25 m) tapa buena parte
de la mesa que tiene detrás cuando el profesor está de pie al frente; en un aula llena eso se
suma fila tras fila. En los ejemplos el aula estándar parte de un 77,8 % y la optimización la
baja a 49,7 %. No es un error: indica cuánta superficie de trabajo queda fuera de la vista
directa. Compara siempre entre variantes del mismo salón más que fijarte en el número absoluto.

**¿Cómo lo bajo?**
Lo que más influye: añadir un punto de recorrido (pasillo lateral o fondo) con parte del
tiempo, subir la altura de los ojos (tarima) y mover el escritorio docente. Prueba con
**Optimizar** y compara con **Escenarios**.

**¿Por qué un alumno sale "en riesgo" si está en primera fila?**
Revisa la orientación y el FOV del observador: si el alumno queda fuera del cono, no cuenta
como visto. También puede taparlo otro alumno desde el ángulo del punto de pasillo.

**¿Se guardan datos de los alumnos?**
No. Los alumnos son figuras virtuales; solo se guardan posiciones y alturas. Los escaneos deben
hacerse con el salón vacío.

**El análisis dice "la grilla tendría N celdas".**
El salón es demasiado grande para una celda de 10 cm (límite: 1 millón de celdas). Revisa que
el contorno esté en metros.
