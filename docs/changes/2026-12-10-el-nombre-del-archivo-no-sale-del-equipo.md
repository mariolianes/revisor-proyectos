# El nombre del archivo del alumno ya no se guarda en la base de datos

## Que cambia

Una entrega que llega por una bandeja se registra apuntando a su copia del
expediente (`02_EXPEDIENTES_ALUMNOS/ALU-…/…/ALU-…_E1_v01.pdf`) y no al
archivo de la bandeja. El original sigue donde lo dejó el docente. Registrar
una entrega pasa a ser un único servicio (`backend/servicios/
registro_entregas.py`) que usan la confirmación manual y, después, el
vigilante de bandejas.

## Por que

Los alumnos nombran el archivo con su nombre, y `nombre_archivo` se guarda en
Supabase: el nombre del alumno salía del equipo del docente, contra la regla
de privacidad (D-013). Visto en la prueba real del 10 de diciembre de 2026.

## Fuente que lo respalda

D-013 y `docs/PENDIENTE_OFICIAL.md` (entrada `proteccion_datos`, resuelta
minimizando lo que sale: «identificador del alumno en lugar del nombre,
correspondencia solo en local»). Diseño `docs/superpowers/specs/
2026-12-10-soltar-y-revisar-design.md`.

## Que arrastra

`localizar`, `leer` y `analizar_entrega` reciben la raíz de expedientes para
encontrar la copia. Las entregas ya registradas con el nombre se limpian con
una herramienta aparte (siguiente cambio). Nada en `criteria/` ni en
`docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna.
