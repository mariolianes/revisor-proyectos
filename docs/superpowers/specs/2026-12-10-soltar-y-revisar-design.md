# Soltar y revisar: el programa trabaja solo y Marcos confirma evaluaciones

Fecha: 2026-12-10. Estado: pendiente de aprobación de Mario.

## Para qué

Marcos quiere **soltar los trabajos en las bandejas y que el sistema haga lo
suyo**, tener **un registro de todo** y **confirmar la evaluación de cada
entrega**. Hoy el programa le obliga a confirmar a mano la identidad de cada
archivo, a lanzar el análisis, y le enseña todo en listas de una sola columna,
sin filtros ni buscador: con 246 alumnos y cuatro fases no se maneja. La
pantalla de revisión obliga a tener el PDF en otra ventana para comprobar las
citas.

Éxito: Marcos deja 50 trabajos en las bandejas, se va, y al volver ve en el
registro cuáles están analizados, cuáles le esperan y cuáles son incidencias;
abre «Por revisar» y confirma una evaluación detrás de otra con el PDF a la
vista.

## Objetivos

1. **Automatización de la entrada.** Mientras el programa está abierto revisa
   las bandejas `PENDIENTES` cada pocos segundos. Lo que identifica con
   seguridad lo registra, lo archiva en el expediente y lo mete en la cola de
   análisis, sin intervención. Lo dudoso lo enseña en Incidencias.
2. **Registro.** Pantalla principal: todos los alumnos × fases, filtrable y
   con resumen de un vistazo.
3. **Por revisar.** Revisión en serie: lista de pendientes, revisión y PDF con
   la cita resaltada, en una sola pantalla.
4. **Aspecto actual y visual** («claro vibrante», ver Estilo).

## No objetivos

- No cambia ningún criterio ni `docs/maestro/`.
- No cambia lo que el análisis produce ni cómo se verifica.
- No se rehace el editor de criterios, Documentos, Estado ni Pendientes más
  allá de encajarlos en el nuevo marco (barra lateral, estilo).

## Antiobjetivos (si pasa esto, ha fallado aunque funcione)

- Que un trabajo se asigne a la persona equivocada sin que nadie lo vea. La
  confirmación automática solo vale para lo que la escalera determinista da
  por seguro; nunca por parecido.
- Que algo se apruebe, se califique o se comunique solo (§13). El sistema
  analiza solo; **evaluar lo confirma siempre Marcos**.
- Que el nombre de un alumno salga del equipo de Marcos (a Supabase o al
  motor).
- Que se pierda una de las garantías que hoy protegen las pruebas de la
  pantalla de revisión (aviso de autoría, citas verificadas, nota pendiente de
  rúbrica, conflicto de versión).

## Decisiones tomadas

- **Identidad automática cuando es segura (opción B).** Decidido por Mario el
  2026-12-10. Cambia D-009 (la identidad la confirmaba Marcos archivo a
  archivo): **pendiente de que Marcos lo ratifique**, y se registra con su
  documento en `docs/changes/` y en `docs/decisions.md`. «Segura» es lo que
  `identificar()` devuelve como `ASIGNADO` (P1 identificador de plataforma, P2
  nombre completo único en la comunidad, P3 nombre parcial confirmado por la
  portada). Todo lo demás es incidencia.
- **Estilo «claro vibrante»**: fondo blanco/gris muy claro, índigo `#4f46e5`
  como color principal, estados con color (verde, ámbar, rojo, índigo para
  «analizando»), píldoras con punto, tarjetas de resumen con icono, tipografía
  Plus Jakarta Sans para títulos e Inter para texto. Referencia:
  `.superpowers/brainstorm/*/content/estilo-registro.html`, opción B.
- **Revisión en tres columnas**: lista de pendientes · revisión · PDF.
  Referencia: `.superpowers/brainstorm/*/content/revision.html`, opción 2.

- **Nombres en pantalla.** Decidido por Mario el 2026-12-10: el registro, la
  lista de Por revisar e Incidencias enseñan **nombre y código** del alumno,
  y se puede buscar por los dos. El nombre sale solo del listado local
  (`datos-locales/listado_alumnado.json`) a través de un endpoint local; no
  se guarda en Supabase ni viaja al motor. Las respuestas de la API que
  llevan nombre no se escriben en ningún log ni fichero.

## Enfoques considerados

1. **Rehacer la capa visual sobre React + Tailwind actuales**, añadiendo
   TanStack Table (tabla sin estilo propio) y pdf.js. Se conserva toda la
   lógica de pantalla y las pruebas que protegen garantías. **Elegido.**
2. Lo mismo con una librería de componentes completa (shadcn/ui). Más rápido
   en detalles, pero mete muchas dependencias y un aspecto genérico; se toma
   como referencia de patrones, no como dependencia.
3. Rehacer con otra tecnología. Descartado: tira las 166 pruebas de pantalla
   sin aportar nada a Marcos.

## Diseño

### Backend

**Vigilante de bandejas** (`backend/servicios/vigilante.py`, hilo de fondo
arrancado en `crear_app` cuando hay carpeta de entregas y raíz de
expedientes; intervalo 10 s; se puede desactivar en pruebas).
En cada pasada, para cada archivo de una bandeja `PENDIENTES` no registrado
ya (misma comparación por ruta relativa que `mirar`):

1. Si el archivo no es admisible (extensión, tamaño, `.doc`, PDF escaneado),
   queda como incidencia con su motivo.
2. Si no, `proponer()` (`backend/servicios/propuesta_bandeja.py`).
   - `codigo_alumno` propuesto ⇒ registrar la entrega exactamente como hace
     hoy `POST /api/entregas` (extraer esa lógica a un servicio común y que el
     endpoint lo llame), archivar en el expediente y añadir a la cola.
   - sin código ⇒ incidencia con el motivo de la escalera.
3. Un archivo que se está copiando todavía (tamaño cambiando entre dos
   pasadas, o de menos de 5 s de antigüedad) se deja para la siguiente.

Los archivos **no se mueven** de `PENDIENTES` (§18.1: mirar no mueve nada; el
original es el que se analiza). Incidencias es una vista, no una carpeta.

**Privacidad del nombre de archivo.** `entrega.nombre_archivo` se guarda hoy
en Supabase y lleva el nombre del alumno (los alumnos nombran el archivo con
su nombre). Se cambia a guardar la ruta **renombrada del expediente**
(`02_EXPEDIENTES_ALUMNOS/ALU-…/…/ALU-…_E1_v01.pdf`), y el análisis lee de esa
copia. La ruta original de la bandeja solo vive en memoria/local para saber
qué archivo ya se procesó (registro local en `datos-locales`, no en
Supabase). El informe (`identificacion.archivo`) pasa a llevar la ruta
renombrada. Las entregas ya registradas con nombre se migran con un script
que reescribe esa columna.

**Endpoints nuevos**

- `GET /api/registro?fase=&ccaa=&centro=&ciclo=&estado=` → filas por alumno
  con, por fase, `{entrega_id, estado, semaforo_propuesto,
  semaforo_final_docente, version}` o vacío; más los contadores del resumen
  (analizándose, por revisar, incidencias, revisadas, sin entregar) y el
  avance por comunidad. Una sola consulta por tabla, sin N+1.
- `GET /api/incidencias` → archivos de bandeja no registrados, con motivo.
  La asignación manual reutiliza `POST /api/entregas` (y entra en la cola).
- `GET /api/entregas/{id}/documento` → el PDF del expediente, para el visor.
- La cola (`/api/cola`) ya existe; el vigilante la alimenta.

### Frontend

**Marco común**: barra lateral fija con Registro, Por revisar (contador),
Incidencias (contador en rojo), Cola de análisis, Alumnos, Informes por
centro, Criterios (documentos y editor), Estado. Cabecera de cada pantalla con
título y acción principal.

**Registro** (pantalla de inicio):
- Cuatro tarjetas: analizándose (n de m), por revisar, incidencias,
  revisadas. Cada una filtra la tabla al pulsarla.
- Tabla TanStack: alumno (código ALU), centro, ciclo, y una columna por fase
  con la píldora de estado/semáforo. Filtros por comunidad, centro, ciclo,
  estado y fase; buscador por código; orden por columna; paginación de 50.
- Barra lateral: avance de la fase activa por comunidad.
- Pulsar una celda abre esa entrega en Por revisar (o su ficha si no está
  analizada).

**Por revisar** (tres columnas):
- Izquierda: lista de entregas en `ANALIZADO`/`EN_REVISION_DOCENTE` con su
  semáforo, filtrable por fase y comunidad.
- Centro: cabecera con semáforo final (Verde/Ámbar/Rojo) y «Confirmar y
  siguiente»; pestañas Valoración · Borrador · Dudas · Autoría · Formato.
  Cada observación: dimensión, nivel, prioridad, texto, cita con enlace
  «pág. N →», y Mantener / Editar / Quitar (las decisiones que ya admite
  `POST /api/entregas/{id}/revision`).
- Derecha: visor pdf.js; al pulsar una observación salta a la página de su
  cita y la resalta; «Ampliar» lo abre a pantalla completa.
- «Confirmar y siguiente» envía la revisión y abre la siguiente pendiente.
- Todo lo que hoy hace `Revision.tsx` (nota pendiente de rúbrica, motivo de
  modificación, síntesis editable, aviso de autoría §13, conflicto de versión)
  se conserva; cambia la distribución, no las reglas.

**Incidencias**: lista con el archivo, la bandeja y el motivo; formulario en
línea para asignar código y fase, que confirma y lo manda a la cola.

**Cola**: el componente actual, restilizado, también como indicador compacto
en la barra lateral («Analizando 3 de 12»).

## Restricciones

- Todo en castellano. Ningún nombre de alumno en el repositorio ni en
  pruebas (códigos tipo `AF023`).
- Hechos = pytest + `npm test` + `tools/verificar_gobernanza.py` en verde.
- El exe empaquetado debe seguir funcionando con doble clic y sin red
  externa para las fuentes: las tipografías se empaquetan, no se cargan de
  Google Fonts.
- pdf.js también va empaquetado (sin CDN).
- Ventana de 1366×768 como mínimo cómodo (portátil de profesor).

## Precisiones tras la revisión del diseño (decisiones de Claude, revisables)

- **Interruptor de la identidad automática.** `REVISOR_IDENTIFICACION_AUTOMATICA`
  en `.env`, por omisión `si` (lo decidió Mario). Con `no`, el vigilante solo
  propone y todo espera confirmación en Incidencias, como hasta hoy. Si Marcos
  no ratifica la opción B, basta con cambiar el valor.
- **Archivos ya procesados: por huella, no por ruta.** El vigilante calcula la
  huella de cada archivo nuevo y lo salta si ya hay una entrega con esa huella
  (dato que ya está en Supabase). Para no releer los archivos en cada pasada,
  guarda en memoria `(ruta, tamaño, fecha) → huella`. Sin registro local nuevo:
  renombrar o mover un archivo ya procesado no crea un duplicado.
- **Otra versión de la misma fase.** Se sigue el §7 tal como ya lo implementa
  la admisión: mismo contenido ⇒ duplicado exacto, no se registra; contenido
  distinto ⇒ se registra como versión siguiente con marca de conflicto de
  versión, **no entra en la cola** y aparece en Incidencias como «elige qué
  versión vale», con el botón que ya existe.
- **Descartar una incidencia.** Botón «Descartar» que la apunta como
  descartada (por huella) en `datos-locales/descartados.json`. No borra ni
  mueve el archivo.
- **Censo y «sin entregar».** Salen de la tabla `alumno` de Supabase, que ya
  tiene comunidad, centro, ciclo y estado de matrícula. El avance por
  comunidad es entregas analizadas o revisadas de la fase ÷ alumnos `ACTIVO`
  de esa comunidad.
- **Mapa de estados a tarjetas.** Analizándose: en la cola o en curso. Por
  revisar: `ANALIZADO`, `BORRADORES_GENERADOS`, `EN_REVISION_DOCENTE`.
  Revisadas: `APROBADO`, `COMUNICADO`. Incidencias: archivos sin identificar
  o no admisibles, entregas `BLOQUEADO`, conflictos de versión y análisis
  fallidos en la cola. «Listas»: `RECIBIDO` fuera de la cola (no debería
  haber con el vigilante activo; si las hay, la cola las ofrece).
- **Resaltado de citas.** Las citas no guardan página: el visor busca el texto
  de la cita en la capa de texto de pdf.js, con espacios y guiones
  normalizados. Si la encuentra, salta y resalta; si no, avisa «no localizada
  en el visor» sin bloquear nada (la verificación de citas del backend sigue
  siendo la garantía). Un `.docx` no tiene visor: se enseña el texto extraído.
- **Migración de `nombre_archivo`.** Antes: exportar la tabla `entrega` y las
  correcciones a un JSON local en `datos-locales/` como copia. Después, un
  script de `tools/` reescribe con la API del almacén (la misma clave de
  servicio que usa el programa) `nombre_archivo` y el campo
  `identificacion.archivo` de los informes guardados. Se ejecuta una vez,
  después de desplegar el código nuevo. Hoy hay muy pocas entregas.
- **Concurrencia.** Vigilante, cola y API en el mismo proceso. El vigilante
  solo registra y encola; el análisis lo sigue haciendo la cola de uno en uno,
  con el candado por entrega que ya existe. Un fallo en una pasada del
  vigilante se apunta y no detiene las siguientes.

## Lo que queda a criterio de quien lo construya

- Iconografía (conjunto de iconos SVG ligero, empaquetado).
- Microinteracciones y animaciones, siempre discretas.
- Cómo se extrae la lógica de confirmar a un servicio común.
- Orden interno de los commits, siempre que cada uno deje los tres
  comprobadores en verde.
