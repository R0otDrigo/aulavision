# Guion de demo (3 minutos)

## Preparación

- `make dev` corriendo; navegador en <http://localhost:5173> a pantalla completa, zoom 100 %.
- Recarga la página justo antes de grabar: arranca con el aula estándar y sin escenarios.
- Ventanas emergentes permitidas para `localhost` (el reporte abre una pestaña).
- Ten a mano `samples/scans/aula_sintetica.glb` en el selector de archivos.
- Snap en 0,10 m (paleta → *Vista*).

## Guion

| Tiempo | Qué hacer | Qué decir |
|---|---|---|
| 0:00–0:20 | Pantalla con el aula estándar y el mapa de calor visible. Señala el panel de métricas. | "AulaVision responde a una pregunta: ¿qué partes del salón no ve el profesor? Esto es un aula de 8 por 6 metros con 30 alumnos virtuales. Verde es lo que el profesor ve, rojo lo que no." |
| 0:20–0:40 | Pasa el ratón por una zona roja detrás de una fila (aparece el tooltip con el %). Señala los dos conos amarillos. | "Se mide a la altura de las mesas. El profesor tiene dos puntos: al frente el 70 % del tiempo y en el pasillo el 30 %. Una cabeza sentada tapa la mesa de atrás; por eso el porcentaje no supervisado es alto." |
| 0:40–1:00 | Pasa el ratón por *Principales oclusores* y *Alumnos en riesgo* para resaltarlos en el plano. | "El panel dice quién tapa más área y qué alumnos tienen su mesa visible menos de la mitad del tiempo." |
| 1:00–1:20 | Escribe "Original" en *Escenarios* → **Guardar escenario**. Arrastra el observador del pasillo hacia el fondo del salón y gira su cono con la manija blanca hacia el frente. | "Guardo esta situación para comparar. Ahora muevo al profesor al fondo. El análisis se recalcula solo, en unos 35 milisegundos." |
| 1:20–1:35 | Guarda el escenario "Fondo". Señala la tabla. | "La tabla compara las dos distribuciones: porcentaje, metros cuadrados y alumnos en riesgo." |
| 1:35–1:55 | **Ctrl+Z** para volver al original. Pulsa **Optimizar**; espera el aviso azul. | "El optimizador prueba cientos de variantes: mover al profesor, añadir un recorrido, mover el escritorio, una tarima. En el aula estándar baja la zona ciega de 77,8 % a 49,7 % en unos dos segundos. Se aplica y se puede deshacer." |
| 1:55–2:10 | Pulsa **Reporte**; muestra la pestaña nueva y desplázate por plano, recomendaciones y variantes. Vuelve a la aplicación. | "El reporte resume todo en una página HTML para compartir con coordinación." |
| 2:10–2:35 | Pulsa **3D**. Gira la cámara. Pulsa **Ver desde los ojos del profesor** y mueve *Inclinación hacia abajo*. | "La misma información en 3D. Y esto es lo que ve el profesor desde su posición: las cabezas de la primera fila tapan las mesas de atrás." |
| 2:35–2:55 | **Volver a la órbita** → **2D**. **Importar escaneo** → `aula_sintetica.glb`. Señala el aviso y el plano detectado. | "Si no quieres dibujar el salón, puedes escanearlo vacío con el móvil, por ejemplo con Polycam o RoomPlan. El importador detecta mesas, sillas, pizarra, columna y puerta; en este escaneo de prueba acierta los 45 objetos. Luego se revisa a mano." |
| 2:55–3:00 | Pulsa **Sentar a todos**. | "Se sientan alumnos virtuales y se analiza igual. Nunca se escanean personas reales." |

## Si algo falla durante la grabación

- El análisis muestra error: pulsa **Reintentar** en el panel de métricas; si persiste, revisa
  que el backend siga en `:8000`.
- La pestaña del reporte no se abre: el navegador la bloqueó; permite ventanas emergentes.
- El escaneo tarda: el primer import carga Open3D y puede tardar unos segundos más que los
  siguientes. Si quieres evitarlo, importa una vez antes de grabar.
