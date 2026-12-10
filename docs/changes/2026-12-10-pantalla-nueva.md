# Pantalla nueva: Registro, Por revisar e Incidencias

## Que cambia

La interfaz pasa a una barra lateral con Registro (todo el alumnado y su
estado por fase), Por revisar (lista, revisión y PDF con la cita resaltada),
Incidencias (lo que el vigilante no resuelve solo), Cola de análisis,
Alumnos, Informes por centro, Criterios y Estado. Estilo «claro vibrante»,
tipografías empaquetadas, sin recursos de red. Desaparece la pantalla
«Entregas»: su bandeja manual queda en Incidencias.

El menú lateral se pliega a una tira de iconos («Ocultar menú») y el programa
lo recuerda. El PDF se pinta al ancho de su columna, de modo que la página se
ve entera y crece al plegar el menú o al ampliar el visor; al pulsar una cita,
el visor baja hasta el resaltado.

Los DOCX, que el docente admite desde decisiones#5, se convierten a PDF con
el Word del propio equipo al registrarlos; se archivan los dos en el
expediente y se analiza el PDF. La portada de un DOCX, para confirmar el
nombre, se lee de su XML. Sin Word, el trabajo queda como incidencia.

## Por que

Petición del docente: soltar los trabajos, tener un registro de todo y
confirmar la evaluación de cada entrega con el trabajo delante. La pantalla
anterior no escalaba a cientos de proyectos. Los DOCX se admitían en la
configuración pero el lector solo abría PDF.

## Fuente que lo respalda

Diseño `docs/superpowers/specs/2026-12-10-soltar-y-revisar-design.md`,
aprobado por Mario el 10 de diciembre de 2026. decisiones#5-extensiones
para los DOCX. D-033 para la identificación automática.

## Que arrastra

Dependencias nuevas del frontend: `pdfjs-dist`, `@fontsource/inter`,
`@fontsource/plus-jakarta-sans`. `backend/extraccion/conversion.py`. Nada
en `criteria/` ni en `docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna.
