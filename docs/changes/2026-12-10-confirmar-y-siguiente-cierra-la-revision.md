# «Confirmar y siguiente» da la corrección por cerrada

## Que cambia

`POST /api/entregas/{id}/revision` admite `cerrar: true`. Con él, y solo con
el semáforo final ya elegido, la entrega pasa a `APROBADO`. Sin él, guardar
la revisión no cambia el estado, como hasta ahora. La pantalla nueva «Por
revisar» lo usa en su botón «Confirmar y siguiente», que además abre la
siguiente entrega pendiente.

## Por que

Hasta hoy ninguna acción llevaba una entrega más allá de `ANALIZADO`: el
registro no podía distinguir lo revisado de lo pendiente, y «Por revisar» no
se vaciaba nunca.

## Fuente que lo respalda

§16.1 del Documento Maestro: `APROBADO` es la «corrección cerrada por el
profesor». §13: la decide el docente, con un gesto expreso; el sistema no
cierra nada solo y no comunica nada al alumno (`COMUNICADO` sigue sin vía
automática). D-016 para el semáforo final.

## Que arrastra

Campo nuevo `cerrar` en `Revision` (`backend/api/analisis.py`) y en
`PeticionRevision` del frontend. Nada en `criteria/` ni en `docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna.
