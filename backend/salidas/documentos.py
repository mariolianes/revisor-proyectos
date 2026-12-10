"""Las dos salidas del §17, como documentos PDF para el expediente.

El informe interno sigue los siete bloques del §17.1 y la devolución los del
borrador (§17.2, Anexo D). Se componen solo con lo que ya está verificado y
guardado: no se pide nada al motor.

Dos reglas del maestro que se cumplen aquí por construcción:

- §18.1, «No mostrar la nota interna en el borrador al alumno»: la devolución
  se compone solo desde `Devolucion`, que no tiene ningún campo de nota.
- §19, «Utilizar códigos de alumno en los archivos del sistema»: el alumno
  aparece por su código; el nombre con el que llegó el archivo -que puede
  llevar el del alumno- no se escribe.
"""

from __future__ import annotations

import io
from datetime import date
from html import escape

import pymupdf

from backend.persistencia.modelos import EntregaRegistrada
from backend.salidas.borrador import Devolucion
from backend.salidas.informe import Informe

_CSS = """
body { font-family: sans-serif; font-size: 10pt; line-height: 1.35; color: #1e293b; }
h1 { font-size: 15pt; margin: 0 0 2pt 0; }
h2 { font-size: 11.5pt; margin: 12pt 0 3pt 0; color: #3730a3; }
p { margin: 0 0 4pt 0; }
.estado { font-size: 9pt; color: #64748b; margin-bottom: 8pt; }
.cita { font-style: italic; color: #475569; margin: 1pt 0 2pt 10pt; }
.dim { font-weight: bold; margin-top: 6pt; }
li { margin-bottom: 2pt; }
"""

_A4 = pymupdf.paper_rect("a4")
_MARGEN = 50


def _pdf(html: str) -> bytes:
    salida = io.BytesIO()
    historia = pymupdf.Story(html=html, user_css=_CSS)
    escritor = pymupdf.DocumentWriter(salida)
    zona = _A4 + (_MARGEN, _MARGEN, -_MARGEN, -_MARGEN)
    queda = True
    while queda:
        dispositivo = escritor.begin_page(_A4)
        queda, _ = historia.place(zona)
        historia.draw(dispositivo)
        escritor.end_page()
    escritor.close()
    return salida.getvalue()


def _lista(elementos: list[str], vacio: str) -> str:
    if not elementos:
        return f"<p>{escape(vacio)}</p>"
    return "<ul>" + "".join(f"<li>{escape(e)}</li>" for e in elementos) + "</ul>"


def _nota(valor: float | None) -> str:
    return "—" if valor is None else f"{valor:.1f}".replace(".", ",")


def _titulo(clase: str, entrega: EntregaRegistrada) -> str:
    return (
        f"<h1>{escape(clase)} · {escape(entrega.codigo_alumno)} · "
        f"{escape(entrega.fase)} · versión {entrega.version}</h1>"
    )


def pdf_del_informe(
    entrega: EntregaRegistrada, informe: Informe, *, aprobado: bool,
    hoy: date | None = None,
) -> bytes:
    hoy = hoy or date.today()
    estado = (
        "Versión aprobada por el docente al cerrar la revisión."
        if aprobado else
        "Borrador del sistema, pendiente de la revisión del docente. No es una corrección cerrada."
    )
    ident = informe.identificacion
    partes = [
        _titulo("Informe interno", entrega),
        f'<p class="estado">{escape(estado)} Generado el {hoy:%d/%m/%Y}.</p>',
        "<h2>Cabecera</h2>",
        f"<p>Alumno: {escape(entrega.codigo_alumno)} · Ciclo: {escape(entrega.ciclo)} · "
        f"Modalidad: {escape(ident.get('modalidad') or '—')} · Fase: {escape(entrega.fase)} · "
        f"Versión: {entrega.version}</p>",
        f"<p>Recibida el {entrega.recibida_en:%d/%m/%Y} · Criterios: "
        f"{escape(entrega.version_criterios)} · Motor: {escape(informe.motor)}</p>",
        "<h2>Control previo</h2>",
        _lista(informe.control_administrativo, "Sin observaciones de control previo."),
        "<h2>Resumen</h2>",
        f"<p>{escape(informe.resumen)}</p>",
    ]
    if informe.sintesis_provisional:
        partes.append(f"<p><b>Síntesis:</b> {escape(informe.sintesis_provisional)}</p>")
    partes.append("<h2>Dimensiones</h2>")
    if not informe.valoraciones:
        partes.append("<p>Sin valoraciones.</p>")
    for v in informe.valoraciones:
        prioridad = f" · {v.prioridad}" if v.prioridad else ""
        partes.append(f'<p class="dim">{escape(v.dimension)} · {escape(v.nivel)}{escape(prioridad)}</p>')
        apartado = f" (apartado {escape(v.evidencia.apartado)})" if getattr(v.evidencia, "apartado", None) else ""
        partes.append(f'<p class="cita">«{escape(v.evidencia.cita)}»{apartado}</p>')
        partes.append(f"<p>{escape(v.observacion)}</p>")
    partes.append("<h2>Continuidad</h2>")
    if informe.continuidad:
        partes.append(_lista(
            [f"{c.dimension}: {c.estado} — {c.motivo}" for c in informe.continuidad], "",
        ))
    else:
        partes.append(f"<p>{escape(informe.continuidad_nota or 'Sin entrega anterior con la que comparar.')}</p>")
    partes.append("<h2>Decisiones</h2>")
    decisiones = (
        [f"Duda: {d}" for d in informe.dudas]
        + [f"Indicio para valorar el docente: {i.descripcion}" for i in informe.indicios]
        + [f"Reparo: {r.detalle}" for r in informe.reparos]
        + [f"Dimensión sin evaluar: {d}" for d in informe.dimensiones_ausentes]
    )
    partes.append(_lista(decisiones, "Ningún campo pendiente de decisión del docente."))
    partes += [
        "<h2>Resultado</h2>",
        f"<p>Semáforo propuesto por el sistema: {escape(informe.semaforo_propuesto)}</p>",
        f"<p>Semáforo final del docente: {escape(informe.semaforo_final_docente or 'sin confirmar')}</p>",
        f"<p>Nota interna propuesta: {_nota(informe.nota_propuesta_sistema)} "
        f"({escape(informe.estado_nota.replace('_', ' '))}) · Nota del docente: "
        f"{_nota(informe.nota_final_docente)}</p>",
    ]
    if informe.motivo_modificacion_nota:
        partes.append(f"<p>Motivo del cambio de nota: {escape(informe.motivo_modificacion_nota)}</p>")
    if informe.recomendacion:
        partes.append(f"<p>Acción recomendada: {escape(informe.recomendacion)}</p>")
    return _pdf("".join(partes))


def texto_de_la_devolucion(devolucion: Devolucion) -> str:
    """El texto tal como se pega en el Aula Virtual (D-004)."""
    lineas = [devolucion.apertura, ""]
    lineas += [f"- {f}" for f in devolucion.fortalezas]
    if devolucion.fortalezas:
        lineas.append("")
    lineas += [f"- {a}" for a in devolucion.acciones]
    if devolucion.acciones:
        lineas.append("")
    lineas.append(devolucion.cierre)
    return "\n".join(lineas).strip()


def pdf_de_la_devolucion(
    entrega: EntregaRegistrada, devolucion: Devolucion, *, aprobada: bool,
    hoy: date | None = None,
) -> bytes:
    hoy = hoy or date.today()
    estado = (
        "Versión aprobada por el docente. Es el texto que se devuelve al alumno."
        if aprobada else
        "Borrador del sistema: el docente lo revisa y ajusta antes de usarlo."
    )
    partes = [
        _titulo("Devolución", entrega),
        f'<p class="estado">{escape(estado)} Generado el {hoy:%d/%m/%Y}.</p>',
        f"<p>{escape(devolucion.apertura)}</p>",
    ]
    if devolucion.fortalezas:
        partes += ["<h2>Lo que funciona</h2>", _lista(devolucion.fortalezas, "")]
    if devolucion.acciones:
        partes += ["<h2>Lo que conviene mejorar</h2>", _lista(devolucion.acciones, "")]
    partes.append(f"<p>{escape(devolucion.cierre)}</p>")
    return _pdf("".join(partes))
