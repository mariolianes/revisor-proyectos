# Cola de análisis: confirmar uno a uno, analizar todas de una vez

## Que cambia

- En la pestaña Entregas aparece «Cola de análisis», con un botón «Analizar
  las N entregas listas». El programa las manda al motor de una en una, sin
  que el docente tenga que entrar en cada ficha. Enseña por cuál va, y se
  puede parar: la que está en marcha termina.
- Confirmar un archivo ya no abre su ficha: el docente se queda en la bandeja
  y confirma el siguiente. Lo que decía la ficha al confirmar (archivado en el
  expediente, ciclo distinto) se enseña en la bandeja.

## Por que

En la instalación en el equipo del docente se pidió poder dejar todos los
trabajos, confirmarlos uno a uno y que el análisis vaya solo, uno detrás de
otro. Con más de doscientos trabajos por entrega, analizar desde cada ficha
no es viable.

## Fuente que lo respalda

Petición del docente en la instalación del 9 de diciembre de 2026. La
confirmación de cada trabajo sigue siendo suya (D-009). La pregunta de
protección de datos se hace igual que en la ficha, una vez para la cola
entera.

## Que arrastra

Nada en `criteria/` ni en `docs/maestro/`. `backend/api/cola.py` analiza por
el mismo camino que el botón de la ficha (`analizar` de
`backend/api/analisis.py`). Pruebas en `tests/backend/test_api_cola.py` y
`frontend/src/componentes/ColaDeAnalisis.test.tsx`.

## Correcciones cerradas afectadas

Ninguna.
