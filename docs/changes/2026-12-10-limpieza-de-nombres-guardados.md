# Limpieza de los nombres de archivo ya guardados en la base de datos

## Que cambia

Nueva herramienta `tools/migrar_nombres_de_archivo.py`, también disponible
como `RevisorDeProyectos.exe --migrar-nombres [--confirmo]`. Pasa cada
entrega guardada con la ruta de la bandeja a su copia del expediente, y
reescribe esa ruta en el informe guardado y en `detalle.nombre_archivo` del
registro de auditoría. Sin `--confirmo` solo cuenta. Antes de escribir deja
una copia en `datos-locales/copia-antes-de-migrar-<fecha>.json`.

## Por que

Las entregas registradas antes del cambio del mismo día guardaron en
Supabase el nombre de archivo del alumno, que lleva su nombre.

## Fuente que lo respalda

D-013 y `docs/PENDIENTE_OFICIAL.md` (`proteccion_datos`). Ver
`docs/changes/2026-12-10-el-nombre-del-archivo-no-sale-del-equipo.md`.

## Que arrastra

Dos métodos nuevos en los almacenes (`actualizar_nombre_archivo`,
`reescribir_archivo_del_informe`). En la auditoría se reescribe solo el
nombre; la huella, que es lo que identifica el archivo según el §19.1, no
cambia. Nada en `criteria/` ni en `docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna: el contenido de los informes no cambia, solo la ruta del archivo.
