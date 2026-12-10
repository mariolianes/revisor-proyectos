# Soltar y revisar — Plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que Marcos suelte los trabajos y el programa los identifique, archive y analice solo, con un registro visual de todo y una pantalla de revisión en serie (lista · revisión · PDF).

**Architecture:** Fase A (backend): un servicio único de registro de entregas que usan el endpoint de confirmar y un vigilante en hilo de fondo; endpoints de registro, incidencias y documento; el nombre del archivo deja de guardarse en Supabase. Fase B (frontend): nuevo marco con barra lateral en estilo «claro vibrante», Registro con TanStack Table, Incidencias y Por revisar en tres columnas con pdf.js. Las garantías de la revisión actual (`Revision.tsx`) se conservan: cambia la distribución, no las reglas.

**Tech Stack:** FastAPI + Python 3.13, pytest; React 19 + Vite + Tailwind 3 + vitest; nuevas dependencias: `@tanstack/react-table`, `pdfjs-dist`, `lucide-react`, `@fontsource/inter`, `@fontsource/plus-jakarta-sans`.

**Spec:** `docs/superpowers/specs/2026-12-10-soltar-y-revisar-design.md`

## Global Constraints

- Todo en castellano: identificadores, comentarios, mensajes, commits.
- Ningún nombre de alumno en el repositorio ni en pruebas: códigos tipo `AF023`, nombres inventados («Ana Ejemplo Prueba»).
- Hecho = `python -m pytest`, `cd frontend && npm test` y `python tools/verificar_gobernanza.py` en verde. Cada commit los deja en verde.
- Cada cambio de comportamiento lleva su fichero en `docs/changes/` con las secciones de `PLANTILLA` («## Que cambia», «## Por que», «## Fuente que lo respalda», «## Que arrastra», «## Correcciones cerradas afectadas»).
- El sistema nunca aprueba, califica ni comunica (§13): evaluar lo confirma siempre Marcos.
- El nombre de un alumno no se guarda en Supabase ni viaja al motor; en pantalla solo desde `datos-locales/listado_alumnado.json`.
- Sin recursos de red en el exe: tipografías, iconos y el worker de pdf.js van empaquetados (nada de CDN ni Google Fonts).
- Estilo: índigo `#4f46e5` principal; verde `#10b981`, ámbar `#f59e0b`, rojo `#ef4444`; títulos Plus Jakarta Sans, texto Inter; píldoras con punto. Referencia visual: `.superpowers/brainstorm/*/content/estilo-registro.html` (opción B) y `revision.html` (opción 2).
- Pantalla mínima cómoda 1366×768.
- Interruptor `REVISOR_IDENTIFICACION_AUTOMATICA` en `.env`, valores `si`/`no`, por omisión `si`.

## Review Focus

1. **Archivo a medio copiar en la bandeja** (Marcos arrastra 50 PDF de golpe): no debe registrarse con huella parcial. Test en Task 2.
2. **El mismo trabajo dejado dos veces o renombrado**: no crea una segunda entrega. Test en Task 2.
3. **Dos alumnos con el mismo nombre en la comunidad**: va a Incidencias, nunca se asigna. Test en Task 2.
4. **Registro con alumnos dados de alta pero sin ninguna entrega** (el caso normal al empezar la fase): filas «sin entregar», sin errores. Test en Task 3.
5. **Cita que el visor no encuentra** (saltos de línea, guiones partidos): la revisión sigue usable y avisa. Test en Task 9.

---

## Fase A — Backend

### Task 1: Servicio único de registro; la entrega apunta a la copia del expediente

**Files:**
- Create: `backend/servicios/registro_entregas.py`
- Modify: `backend/api/entregas.py` (el cuerpo de `confirmar` pasa a llamar al servicio), `backend/servicios/lectura_objetiva.py:177` (`localizar`), `backend/servicios/propuesta_bandeja.py` (`archivar_en_expediente` se usa desde el servicio)
- Test: `tests/servicios/test_registro_entregas.py`, ajustar `tests/backend/test_api_entregas*.py` si comprueban `nombre_archivo`
- Create: `docs/changes/2026-12-10-el-nombre-del-archivo-no-sale-del-equipo.md`

**Interfaces:**
- Produces: `registrar_entrega(*, origen: Path, relativa: str, codigo_alumno: str, ciclo: str, fase: str, version: int, modalidad: str | None, configuracion: Configuracion, raiz: Path, almacen) -> ResultadoDeRegistro`
  - `ResultadoDeRegistro(BaseModel)`: `entrega: EntregaRegistrada`, `ya_estaba: bool`, `avisos: list[str]`.
  - Lanza `ValueError` con mensaje para el docente en conflicto de atribución (lo que hoy hace `almacen.registrar`).
- Produces: `localizar(carpeta: Path, nombre: str, raiz_expedientes: Path | None = None) -> Path | None`: si `nombre` empieza por `02_EXPEDIENTES_ALUMNOS/` y hay `raiz_expedientes`, resuelve contra ella; si no, lo de hoy.
- Consumes: `archivar_en_expediente(...)` de `propuesta_bandeja.py`.

Orden dentro del servicio: huella → si `almacen.por_huella` ya la tiene, devolver `ya_estaba=True` sin copiar → archivar en el expediente → `EntregaNueva(nombre_archivo=<ruta del expediente>)` → registrar. Si no hay `raiz_expedientes` configurada, `nombre_archivo` sigue siendo la ruta relativa de la bandeja (modo sin expedientes, las pruebas antiguas).

- [ ] **Step 1: Tests que fallan**

```python
def test_la_entrega_guarda_la_ruta_del_expediente_sin_el_nombre(tmp_path): ...
    # bandeja AND_ANDALUCIA/E01/PENDIENTES/Ana_Ejemplo_Prueba.pdf
    assert r.entrega.nombre_archivo == \
        "02_EXPEDIENTES_ALUMNOS/AF023/02_ENTREGA_1/00_ORIGINAL/AF023_E1_v01.pdf"
    assert "Ejemplo" not in r.entrega.nombre_archivo

def test_el_mismo_contenido_no_se_registra_dos_veces(tmp_path):
    assert segundo.ya_estaba is True and len(almacen.listar()) == 1

def test_la_ficha_se_lee_desde_la_copia_del_expediente(tmp_path):
    # tras registrar, leer() de lectura_objetiva encuentra el PDF aunque se borre el de la bandeja
```

- [ ] **Step 2:** `python -m pytest tests/servicios/test_registro_entregas.py -v` → FAIL (módulo no existe).
- [ ] **Step 3:** Implementar el servicio, `localizar` con `raiz_expedientes` y pasarla en sus dos llamadas de `lectura_objetiva.py`; `confirmar` en `entregas.py` llama al servicio y conserva sus avisos actuales (ciclo distinto, modalidad, ya registrada, archivado).
- [ ] **Step 4:** `python -m pytest -q` → todo verde.
- [ ] **Step 5:** Commit `refactor: un servicio único registra entregas y guarda la ruta del expediente`.

### Task 2: El vigilante de bandejas

**Files:**
- Create: `backend/servicios/vigilante.py`, `backend/servicios/descartes.py`
- Modify: `backend/configuracion.py` (leer `REVISOR_IDENTIFICACION_AUTOMATICA`), `backend/app.py` (arrancar el hilo; parámetro `vigilar: bool = True` en `crear_app`, las pruebas existentes pasan `False` vía fixture común), `backend/api/cola.py` (función pública `encolar(app, ids: list[str]) -> None` reutilizada por `lanzar_cola`), `paquete/.env.example`
- Test: `tests/servicios/test_vigilante.py`
- Create: `docs/changes/2026-12-10-el-programa-identifica-y-analiza-solo.md`; actualizar D-009 en `docs/decisions.md` (identidad automática cuando es segura, decidido por Mario, pendiente de ratificar por Marcos)

**Interfaces:**
- Produces: `class Vigilante` con `pasada() -> ResumenDePasada` (síncrona, testeable) y `arrancar(intervalo_s: float = 10.0)` / `parar()`.
  - `ResumenDePasada`: `registradas: list[str]` (ids), `incidencias: list[Incidencia]`, `esperando: list[str]` (rutas a medio copiar).
  - `Incidencia(BaseModel)`: `huella: str | None`, `relativa: str`, `comunidad: str`, `fase: str`, `motivo: str`, `tipo: Literal["sin_identificar", "no_admisible", "conflicto_version", "analisis_fallido", "bloqueada"]`, `entrega_id: str | None`.
  - `vigilante.incidencias() -> list[Incidencia]`: las de la última pasada más las de la cola (`resultados` con `correcto=False`), sin las descartadas.
- Produces: `Descartes(carpeta: Path)` con `descartar(huella: str)`, `esta(huella: str) -> bool`; fichero `datos-locales/descartados.json`.
- Consumes: `proponer` (propuesta_bandeja), `registrar_entrega` (Task 1), `encolar`.

Reglas de cada pasada (en este orden): archivo con `st_mtime` de hace menos de 5 s o tamaño distinto al de la pasada anterior ⇒ `esperando`; no admisible (reutilizar `_problema_del_archivo` de `admision.py`) ⇒ incidencia; huella calculada con caché en memoria `(ruta, tamaño, mtime) → huella`; huella ya registrada o descartada ⇒ se ignora; con interruptor `no` ⇒ todo es incidencia `sin_identificar` con la propuesta en el motivo; `proponer` sin código ⇒ incidencia; con código ⇒ `registrar_entrega`; si la entrega queda con `marca_admision == CONFLICTO_DE_VERSION` ⇒ incidencia `conflicto_version`, no se encola; si no ⇒ `encolar`. Una excepción en un archivo se apunta como incidencia y no corta la pasada.

- [ ] **Step 1: Tests que fallan** (con `AlmacenEnMemoria`, `ProveedorSimulado`, PDFs de `escribir_pdf`, listado local con nombres inventados)

```python
def test_un_trabajo_identificado_se_registra_y_se_encola(...)
def test_un_archivo_recien_copiado_espera_a_la_siguiente_pasada(...)   # Review Focus 1
def test_el_mismo_contenido_renombrado_no_crea_otra_entrega(...)        # Review Focus 2
def test_dos_alumnos_con_el_mismo_nombre_van_a_incidencias(...)        # Review Focus 3
def test_con_el_interruptor_apagado_nada_se_registra_solo(...)
def test_una_version_distinta_queda_como_conflicto_y_no_se_analiza(...)
def test_una_incidencia_descartada_no_vuelve_a_salir(...)
def test_un_doc_antiguo_es_incidencia_no_admisible(...)
```

- [ ] **Step 2:** `python -m pytest tests/servicios/test_vigilante.py -v` → FAIL.
- [ ] **Step 3:** Implementar; el hilo es `daemon`, nombre `vigilante-de-bandejas`, y `crear_app` lo guarda en `app.state.vigilante`.
- [ ] **Step 4:** `python -m pytest -q` → verde (las pruebas de API existentes no deben arrancar el hilo).
- [ ] **Step 5:** Commit `feat: el programa identifica, archiva y analiza solo lo que llega a las bandejas`.

### Task 3: Endpoints de registro, incidencias y documento

**Files:**
- Create: `backend/api/registro.py`
- Modify: `backend/app.py` (router), `backend/api/entregas.py` (`GET /api/entregas/{id}/documento`)
- Test: `tests/backend/test_api_registro.py`

**Interfaces (JSON):**
- `GET /api/registro?fase=E1` →
  `{ "filas": [{ "student_id", "nombre" (del listado local o ""), "ccaa", "centro", "ciclo", "fases": { "E1": null | {"entrega_id","estado","semaforo_propuesto","semaforo_final","version","en_cola": bool} , "E2":…, "E3":…, "FINAL":… } }],`
  `  "resumen": {"analizandose","total_cola","por_revisar","incidencias","revisadas","sin_entregar"},`
  `  "avance": [{"ccaa","hechas","total"}] }`
  Solo alumnos `ACTIVO`. Una llamada a `listar_alumnos`, una a `listar`, una a `listar_semaforos`. «Revisadas»: `APROBADO`/`COMUNICADO`; «por revisar»: `ANALIZADO`/`BORRADORES_GENERADOS`/`EN_REVISION_DOCENTE`; `avance.hechas`: entregas de la fase pedida en por revisar o revisadas; `sin_entregar` y `avance.total` sobre la fase pedida.
- `GET /api/incidencias` → `list[Incidencia]` (Task 2), con `nombre_propuesto` vacío (el nombre del archivo ya lo ve en la ruta).
- `POST /api/incidencias/descartar` `{huella}` → 204.
- `GET /api/entregas/{id}/documento` → `FileResponse` del archivo que resuelve `localizar` (PDF `application/pdf`; DOCX devuelve `{texto}` extraído con la extracción existente).
- `GET /api/vigilante` → `{activo: bool, automatico: bool, ultima_pasada: datetime | null}`.

- [ ] **Step 1: Tests que fallan**

```python
def test_el_registro_incluye_a_quien_no_ha_entregado(...)   # Review Focus 4: fases E1 = None, resumen.sin_entregar == 2
def test_el_registro_cuenta_por_revisar_y_revisadas(...)
def test_el_nombre_sale_del_listado_local(...)               # "Ana Ejemplo Prueba"
def test_los_dados_de_baja_no_cuentan(...)
def test_el_documento_se_sirve_desde_el_expediente(...)
def test_descartar_quita_la_incidencia(...)
```

- [ ] **Step 2:** `python -m pytest tests/backend/test_api_registro.py -v` → FAIL.
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** `python -m pytest -q` → verde.
- [ ] **Step 5:** Commit `feat: registro, incidencias y documento por API`.

### Task 4: Limpieza de nombres ya guardados en Supabase

**Files:**
- Create: `tools/migrar_nombres_de_archivo.py` con `main(argv: list[str]) -> int`
- Modify: `backend/__main__.py`: `RevisorDeProyectos.exe --migrar-nombres [--confirmo]` llama a `main` y sale sin arrancar el servidor (Marcos no tiene Python)
- Modify: `backend/persistencia/memoria.py`, `backend/persistencia/supabase.py`, `backend/persistencia/modelos.py` (protocolo): `actualizar_nombre_archivo(entrega_id: str, nombre: str) -> None` y `reescribir_archivo_del_informe(entrega_id: str, nombre: str) -> None`
- Test: `tests/tools/test_migrar_nombres_de_archivo.py`

Comportamiento: con `--confirmo` (sin él, solo enseña cuántas entregas cambiaría). Antes de escribir, exporta `entrega` y `correccion` a `datos-locales/copia-antes-de-migrar-<fecha>.json`. Para cada entrega cuyo `nombre_archivo` no empiece por `02_EXPEDIENTES_ALUMNOS/`: archiva la copia en el expediente si falta (busca el original con `localizar`), reescribe `nombre_archivo` y `informe.identificacion.archivo`. Si el original ya no está, lo deja y lo lista al final. Idempotente.

- [ ] **Step 1:** Tests: `test_sin_confirmar_no_cambia_nada`, `test_reescribe_ruta_e_informe`, `test_hace_copia_antes`, `test_dos_pasadas_dan_lo_mismo`, `test_un_original_desaparecido_se_lista_y_no_rompe`.
- [ ] **Step 2:** FAIL. **Step 3:** Implementar. **Step 4:** `python -m pytest -q` verde.
- [ ] **Step 5:** Commit `feat: herramienta para sacar los nombres de archivo de Supabase`. (Se ejecuta en el equipo de Marcos tras desplegar; ver Task 11.)

## Fase B — Frontend

### Task 5: Base visual y marco con barra lateral

**Files:**
- Modify: `frontend/package.json` (dependencias de la cabecera), `frontend/tailwind.config.*` (tokens nuevos: `indigo`, `exito`, `aviso`, `peligro`, `fondo #f6f7fb`, `borde #e9ebf2`; fuentes `titulo`: Plus Jakarta Sans, `base`: Inter), `frontend/src/estilos.css`, `frontend/src/main.tsx` (importar `@fontsource/*`), `frontend/src/App.tsx`
- Create: `frontend/src/componentes/marco/BarraLateral.tsx`, `frontend/src/componentes/ui/Pildora.tsx`, `frontend/src/componentes/ui/Tarjeta.tsx`, `frontend/src/componentes/ui/Boton.tsx`
- Test: `frontend/src/App.test.tsx` (adaptar), `frontend/src/componentes/marco/BarraLateral.test.tsx`

**Interfaces:**
- `type Vista = "registro" | "revisar" | "incidencias" | "cola" | "alumnos" | "informes" | "criterios" | "estado"`; vista inicial `"registro"`. `criterios` agrupa Documentos, Pendientes y el Editor actuales.
- `<Pildora tono="exito"|"aviso"|"peligro"|"proceso"|"neutro" punto?: boolean>{texto}</Pildora>` — `proceso` (índigo) parpadea el punto.
- `<BarraLateral vista onCambiar contadores={{revisar, incidencias}} cola={EstadoDeCola|null} />`, la cola como «Analizando 3 de 12».
- Las vistas que aún no existen (registro, revisar, incidencias) muestran temporalmente la `Entregas` actual, para que cada commit sea usable.

- [ ] Steps: tests de navegación (barra con 8 entradas; contadores pintados; vista inicial Registro) → FAIL → implementar → `npm test` y `npx tsc -b` verde → commit `feat: marco nuevo con barra lateral y estilo claro vibrante`.

### Task 6: Registro

**Files:**
- Create: `frontend/src/paginas/Registro.tsx`, `frontend/src/componentes/registro/TablaRegistro.tsx`, `frontend/src/componentes/registro/Resumen.tsx`
- Modify: `frontend/src/lib/api.ts` (`registro(fase)`), `frontend/src/lib/tipos.ts` (`FilaRegistro`, `RespuestaRegistro` como el JSON de Task 3)
- Test: `frontend/src/paginas/Registro.test.tsx`

Comportamiento: selector de fase (E1 por omisión); cuatro tarjetas que filtran al pulsarlas; filtros comunidad/centro/ciclo/estado; buscador que compara sin tildes ni mayúsculas contra nombre y código; orden por columna; 50 filas por página; avance por comunidad en la barra lateral de la página; celda de fase → `alAbrir(entrega_id)` (a Por revisar si está analizada, a la ficha si no). Refresco cada 10 s mientras la pestaña está visible.

- [ ] Steps: tests (`busca por nombre sin tildes`, `la tarjeta Por revisar filtra`, `sin entregas enseña «Sin entregar»`, `pulsar una celda analizada abre la revisión`) → FAIL → implementar → verde → commit `feat: pantalla de registro`.

### Task 7: Incidencias

**Files:**
- Create: `frontend/src/paginas/Incidencias.tsx`
- Modify: `api.ts` (`incidencias()`, `descartarIncidencia(huella)`), `tipos.ts` (`Incidencia`)
- Test: `frontend/src/paginas/Incidencias.test.tsx`

Comportamiento: tarjetas agrupadas por tipo. `sin_identificar`: formulario en línea (código, buscador por nombre que rellena el código desde el registro, ciclo autocompletado, fase fijada por la carpeta) que llama a `api.confirmar` y después a `api.lanzarCola(true)`. `conflicto_version`: enlace a la ficha con «Esta es la versión que vale». `analisis_fallido`: botón reintentar (cola). Todas: «Descartar».

- [ ] Steps: tests (`asignar a mano confirma y encola`, `descartar la quita`, `el conflicto lleva a elegir versión`) → FAIL → implementar → verde → commit `feat: pantalla de incidencias`.

### Task 8: Visor de PDF con cita resaltada

**Files:**
- Create: `frontend/src/componentes/revision/VisorPdf.tsx`, `frontend/src/lib/buscarCita.ts`
- Modify: `vite.config.*` (worker de `pdfjs-dist` empaquetado con `?url`)
- Test: `frontend/src/lib/buscarCita.test.ts`, `frontend/src/componentes/revision/VisorPdf.test.tsx` (con pdf.js simulado)

**Interfaces:**
- `buscarCita(paginas: string[], cita: string) -> {pagina: number, inicio: number, fin: number} | null` — normaliza NFKC, espacios, guiones de corte (`-\n`), comillas tipográficas; busca la cita entera y, si no, sus primeras 12 palabras.
- `<VisorPdf url cita?: string ampliado? onAmpliar />` — al cambiar `cita`, salta a la página y resalta; si `buscarCita` da `null`, enseña «No se ha localizado esta cita en el visor».

- [ ] Steps: tests de `buscarCita` (`encuentra con saltos de línea`, `encuentra con guion de corte`, `devuelve null si no está`) y del visor (`sin encontrar avisa y no rompe`) → FAIL → implementar → verde → commit `feat: visor de PDF que salta a la cita`.

### Task 9: Por revisar en tres columnas

**Files:**
- Create: `frontend/src/paginas/PorRevisar.tsx`, `frontend/src/componentes/revision/ListaPendientes.tsx`
- Modify: `frontend/src/paginas/Revision.tsx` (se parte en un componente `PanelDeRevision` sin cabecera de página, con pestañas Valoración · Borrador · Dudas · Autoría · Formato; la lógica de decisiones, nota, síntesis, autoría y conflicto no cambia), `frontend/src/componentes/Observacion.tsx` (estilo nuevo; al pulsar emite `alSeleccionar(cita)`)
- Test: `frontend/src/paginas/PorRevisar.test.tsx`; las pruebas existentes de `Revision.test.tsx` deben seguir pasando contra `PanelDeRevision` (adaptar solo el montaje, no las aserciones)

Comportamiento: izquierda, pendientes (`ANALIZADO`/`BORRADORES_GENERADOS`/`EN_REVISION_DOCENTE`) con nombre, código y semáforo, filtrables por fase y comunidad; centro, `PanelDeRevision` con selector de semáforo final y «Confirmar y siguiente» (envía `POST /revision` y abre la siguiente de la lista); derecha, `VisorPdf` del documento de la entrega, que sigue a la observación seleccionada. Si la lista queda vacía: «No queda nada por revisar».

- [ ] Steps: tests (`confirmar y siguiente avanza`, `seleccionar una observación pasa su cita al visor`, `cita no localizada no bloquea confirmar` — Review Focus 5, `todas las aserciones de Revision.test.tsx pasan`) → FAIL → implementar → verde → commit `feat: revisión en serie con lista, revisión y PDF`.

### Task 10: Resto de pantallas al estilo nuevo

**Files:**
- Modify: `frontend/src/paginas/Alumnos.tsx`, `Informes.tsx`, `Documentos.tsx`, `Estado.tsx`, `Pendientes.tsx`, `Editor.tsx`, `Ficha.tsx`, `frontend/src/componentes/ColaDeAnalisis.tsx`, `ArchivoPendiente.tsx`
- Delete: `frontend/src/paginas/Entregas.tsx` y su test cuando Registro + Incidencias + Cola cubren su función (la bandeja manual queda dentro de Incidencias)

Solo clases y componentes `ui/`; ningún cambio de comportamiento. Las pruebas existentes siguen pasando sin tocar sus aserciones (salvo las de `Entregas`, que se borran con ella).

- [ ] Steps: `npm test` verde → `npx tsc -b` verde → commit `style: el resto de pantallas al estilo nuevo`.

### Task 11: Empaquetado y prueba en el exe

**Files:**
- Modify: `tools/empaquetar.py` si hace falta incluir fuentes o el worker; `paquete/PRIMEROS-PASOS.txt` (nuevo flujo: soltar → Registro → Por revisar; interruptor), `paquete/LEEME.txt`
- Create: `docs/changes/2026-12-10-pantalla-nueva.md`

- [ ] **Step 1:** `python tools/empaquetar.py` → `dist/RevisorDeProyectos.exe`.
- [ ] **Step 2:** Prueba en carpeta limpia del scratchpad, sin red para fuentes: arrancar, importar un listado inventado de 3 alumnos, soltar 3 PDF (uno identificable, uno ambiguo, uno `.doc`), esperar 20 s y comprobar por API: 1 entrega en cola, 2 incidencias; `GET /api/registro` con nombres; `GET /api/entregas/{id}/documento` 200.
- [ ] **Step 3:** Captura de las tres pantallas principales con el navegador headless para enseñárselas a Mario.
- [ ] **Step 4:** Los tres comprobadores en verde; commit y push a `beta-demo-diciembre`.
- [ ] **Step 5:** Instrucciones para Mario: cambiar el exe en el equipo de Marcos y ejecutar una vez `RevisorDeProyectos.exe --migrar-nombres` (ver cuántas), y después `--migrar-nombres --confirmo`.
