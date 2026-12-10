# El programa identifica, archiva y analiza solo lo que llega a las bandejas

## Que cambia

Un vigilante revisa las bandejas `PENDIENTES` cada 10 segundos mientras el
programa está abierto. Lo que identifica con seguridad lo registra, lo
archiva en el expediente y lo mete en la cola de análisis. Lo dudoso, lo no
admisible y las versiones nuevas de una fase ya entregada quedan como
incidencias. Las incidencias se pueden descartar (`datos-locales/
descartados.json`). Interruptor `REVISOR_IDENTIFICACION_AUTOMATICA` en el
`.env`, `si` por omisión.

## Por que

Petición del docente: soltar los trabajos y que el sistema haga lo suyo.

## Fuente que lo respalda

D-033 en `docs/decisions.md` (modifica D-009; decidida por Mario el 10 de
diciembre de 2026, pendiente de ratificar por Marcos). Diseño
`docs/superpowers/specs/2026-12-10-soltar-y-revisar-design.md`.

## Que arrastra

`crear_app` arranca el vigilante cuando hay carpeta de entregas y raíz de
expedientes. La cola expone `encolar` para el vigilante. Nada en `criteria/`
ni en `docs/maestro/`.

## Correcciones cerradas afectadas

Ninguna.
