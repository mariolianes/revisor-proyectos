# El programa prepara sus carpetas al arrancar

**Fecha:** 2026-12-09
**Autor:** Marcos / colaborador técnico

## Que cambia

- Al arrancar se crean las carpetas del `.env` y la estructura fija del
  curso si faltan (`backend/arranque.py`). Antes había que lanzar
  `tools/crear_estructura_expedientes.py --base --confirmo`.
- Empaquetado, si falta `.env` al lado del ejecutable, se crea copiando
  `.env.example`.
- `config/centros.yaml` recibe los nueve centros de CESUR.
- La familia `gpt-6` se trata como `gpt-5.6`: no admite `temperature` y sí
  `reasoning.effort`. Se añaden las tarifas de `gpt-6-luna` y
  `gpt-6.1-terra`. **El modelo configurado no cambia**: sigue siendo
  `gpt-5.6-luna` hasta compararlo con entregas reales.

## Por que

El docente recibe un ejecutable y no tiene Python: el paso manual de las
carpetas no lo podía dar, y sin ellas `cargar` descartaba la configuración y
el programa arrancaba con avisos rojos sobre carpetas que nadie le había
pedido crear. Los centros los propuso él por correo el 2026-12-09, antes de
importar el listado real. La familia `gpt-6` se midió contra la API el mismo
día: los dos modelos devuelven 400 a `temperature` y aceptan
`reasoning.effort`. Sin esto, probar uno de ellos rompería el análisis.

## Fuente que lo respalda

Ninguna normativa: es configuración y arranque, no criterio. El catálogo de
centros es la propuesta del docente del 2026-12-09.

## Que arrastra

`backend/arranque.py`, `backend/__main__.py`, `config/centros.yaml`,
`backend/analisis/openai.py`, `config/precios_openai.yaml`, `paquete/`,
`docs/INSTALACION.md` y `tests/backend/test_arranque.py`. No se toca ninguna
prosa normativa ni ningún criterio. Los expedientes de alumno se siguen
creando en la admisión, uno a uno, no al arrancar ni al importar.

## Correcciones cerradas afectadas

Ninguna: no hay correcciones aprobadas todavía (la base está vacía).
