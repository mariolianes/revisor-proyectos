# Las dos salidas quedan en el expediente, y el recorrido del §16.1 se completa

## Que cambia

- Al analizar, el informe interno y el borrador de devolución se guardan en
  PDF en la carpeta de la entrega: `02_INFORME_INTERNO/…_INFORME_INTERNO.pdf`
  y `03_FEEDBACK_DOCENTE/…_FEEDBACK_BORRADOR.pdf`. La entrega pasa a
  `BORRADORES_GENERADOS` cuando existen las dos.
- Guardar la revisión sin cerrarla deja la entrega en `EN_REVISION_DOCENTE`.
- El docente puede ajustar el texto de la devolución. Pasa por las mismas
  reglas que el del motor: sin nota, sin «apto», sin indicios de autoría.
- Al cerrar con «Confirmar» se guardan las versiones aprobadas:
  `…_INFORME_INTERNO_APROBADO.pdf` y `…_FEEDBACK_APROBADO.pdf`. Si el disco
  falla, la revisión queda guardada pero no se da por cerrada.
- El docente marca la devolución como entregada al alumno: `COMUNICADO`.
- La pantalla puede pedir la lista de archivos de una entrega con su ruta
  completa y abrir su carpeta en el Explorador.
- Nada se pisa: un archivo que ya existe hace que el nuevo lleve `_2`, `_3`.

## Por que

El maestro lo pide y no se hacía: §15.2 (la carpeta de cada entrega guarda
«entrada, borradores y versión aprobada»), §15.3 (sufijos), §16.9 y §16.11
(«se guardan las versiones aprobadas»), §16.1 (estados), §16.10 y §21.1
(salidas editables) y D-004 (texto aprobado listo para copiar y marca de
comunicado). Lo detectó Mario al preguntar si la valoración final se guardaba
en la carpeta del alumno.

## Fuente que lo respalda

`docs/maestro/01-documento-maestro.md` §15.2, §15.3, §16, §16.1, §17, §18.1,
§19; `docs/maestro/05-decisiones-arquitectura.md` decisiones#2-identificador
(el nombre de la entrega) y decisiones#8 (nada se borra); D-004.

## Que arrastra

`config/estructura_expedientes.yaml` gana `salidas_de_entrega` (D-024: las
carpetas y los sufijos no se escriben en Python). Archivos nuevos:
`backend/salidas/documentos.py` y `backend/servicios/salidas_en_expediente.py`.
Puntos nuevos de la API: `GET /api/entregas/{id}/archivos`,
`POST /api/entregas/{id}/abrir-carpeta` y `POST /api/entregas/{id}/comunicada`.
`POST /revision` admite `devolucion`. Nada en `criteria/` ni en
`docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna: las ya cerradas no tienen archivos aprobados en su carpeta. Si se
quiere, basta con volver a abrirlas y confirmar.
