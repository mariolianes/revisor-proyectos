# La pantalla Entregas propone alumno y fase para lo que llega por las bandejas

## Que cambia

La pantalla Entregas proponía de quién era un archivo leyendo solo la
convención antigua del nombre (CODIGO_CICLO_FASE_FECHA_VERSION). Ahora, para
los archivos que están en una bandeja `<comunidad>/<E0x>/PENDIENTES`:

- la fase sale de la carpeta (`E01` es `E1`);
- el alumno se propone con la escalera determinista de identificación
  (nombre del archivo y portada, entre los alumnos de esa comunidad);
- al confirmar, se deja una copia renombrada `ALU-…_E1_v01.pdf` en el
  expediente del alumno, que se crea si no existía. El original no se toca.

Sigue siendo una propuesta: el docente confirma.

## Por que

En la instalación en el equipo del docente (9 de diciembre de 2026) el primer
trabajo real, con el nombre que se pidió a los alumnos, llegó sin propuesta y
con un aviso de convención no cumplida. La identificación por nombre ya
existía (`backend/servicios/admision.py`) pero no estaba enganchada a esa
pantalla.

## Fuente que lo respalda

`decisiones#6-identificacion` (escalera determinista), `decisiones#2-
identificador` (el sistema renombra después) y `decisiones#9-carpetas`
(la fase la da la carpeta de la bandeja).

## Que arrastra

Nada en `criteria/` ni en `docs/maestro/`. Código en
`backend/servicios/propuesta_bandeja.py` y `backend/api/entregas.py`, con sus
pruebas en `tests/backend/test_propuesta_bandeja.py`.

## Correcciones cerradas afectadas

Ninguna.
