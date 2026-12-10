import { getDocument, GlobalWorkerOptions } from "pdfjs-dist"
import trabajador from "pdfjs-dist/build/pdf.worker.min.mjs?url"
import { useEffect, useRef, useState } from "react"

import { buscarCita, normalizarTexto } from "../../lib/buscarCita"
import { escalaParaAncho } from "../../lib/escalaPdf"
import type { CitaEncontrada } from "../../lib/buscarCita"

// El trabajador va empaquetado con el programa: sin red, sin CDN.
GlobalWorkerOptions.workerSrc = trabajador

interface Trozo {
  str: string
  transform: number[]
  width: number
  height: number
}

interface PaginaPdf {
  getViewport: (o: { scale: number }) => {
    width: number
    height: number
    convertToViewportRectangle: (r: number[]) => number[]
  }
  getTextContent: () => Promise<{ items: unknown[] }>
  render: (o: { canvasContext: CanvasRenderingContext2D; viewport: unknown }) => { promise: Promise<void> }
}

interface DocumentoPdf {
  numPages: number
  getPage: (n: number) => Promise<PaginaPdf>
  destroy: () => void
}

interface Caja { izquierda: number; arriba: number; ancho: number; alto: number }

function trozosDe(items: unknown[]): Trozo[] {
  return items.filter((i): i is Trozo => typeof (i as Trozo).str === "string" && (i as Trozo).str.trim() !== "")
}

/** El PDF de la entrega, con la página de la cita y la cita resaltada. */
export function VisorPdf({
  url, cita, ampliado = false, onAmpliar,
}: { url: string; cita?: string; ampliado?: boolean; onAmpliar?: () => void }) {
  const [documento, setDocumento] = useState<DocumentoPdf | null>(null)
  const [textos, setTextos] = useState<Trozo[][]>([])
  const [paginaActual, setPaginaActual] = useState(1)
  const [resaltado, setResaltado] = useState<CitaEncontrada | null>(null)
  const [noEncontrada, setNoEncontrada] = useState(false)
  const [cajas, setCajas] = useState<Caja[]>([])
  const [tamano, setTamano] = useState({ ancho: 0, alto: 0 })
  const [error, setError] = useState("")
  const lienzo = useRef<HTMLCanvasElement>(null)
  const marco = useRef<HTMLDivElement>(null)
  // El ancho útil de la columna: la página se pinta para llenarlo.
  const [anchoDisponible, setAnchoDisponible] = useState(0)

  useEffect(() => {
    const elemento = marco.current
    if (!elemento || typeof ResizeObserver === "undefined") return
    const medir = () => setAnchoDisponible(Math.floor(elemento.clientWidth - 24))  // p-3 a cada lado
    medir()
    const observador = new ResizeObserver(medir)
    observador.observe(elemento)
    return () => observador.disconnect()
  }, [])

  useEffect(() => {
    let vivo = true
    let cargado: DocumentoPdf | null = null
    setDocumento(null)
    setError("")
    ;(async () => {
      try {
        cargado = (await getDocument({ url }).promise) as unknown as DocumentoPdf
        const trozos: Trozo[][] = []
        for (let n = 1; n <= cargado.numPages; n++) {
          const p = await cargado.getPage(n)
          trozos.push(trozosDe((await p.getTextContent()).items))
        }
        if (vivo) { setTextos(trozos); setDocumento(cargado) }
      } catch (e) {
        if (vivo) setError(e instanceof Error ? e.message : "No se ha podido abrir el PDF.")
      }
    })()
    return () => { vivo = false; cargado?.destroy() }
  }, [url])

  useEffect(() => {
    if (!documento || !cita) { setResaltado(null); setNoEncontrada(false); return }
    const r = buscarCita(textos.map((t) => t.map((x) => x.str).join(" ")), cita)
    setResaltado(r)
    setNoEncontrada(r === null)
    if (r) setPaginaActual(r.pagina)
  }, [documento, textos, cita])

  useEffect(() => {
    if (!documento) return
    let vivo = true
    ;(async () => {
      const p = await documento.getPage(paginaActual)
      const escala = escalaParaAncho(anchoDisponible, p.getViewport({ scale: 1 }).width)
      const vista = p.getViewport({ scale: escala })
      setTamano({ ancho: vista.width, alto: vista.height })
      const contexto = lienzo.current?.getContext?.("2d") ?? null
      if (lienzo.current && contexto) {
        lienzo.current.width = vista.width
        lienzo.current.height = vista.height
        await p.render({ canvasContext: contexto, viewport: vista }).promise
      }
      if (!vivo) return
      // Las cajas de los trozos de texto que caen dentro de la cita.
      const nuevas: Caja[] = []
      if (resaltado && resaltado.pagina === paginaActual) {
        const trozos = textos[paginaActual - 1] ?? []
        let acumulado = ""
        for (const t of trozos) {
          const antes = normalizarTexto(acumulado).length
          acumulado = acumulado ? `${acumulado} ${t.str}` : t.str
          const despues = normalizarTexto(acumulado).length
          if (despues > resaltado.inicio && antes < resaltado.fin) {
            const [x, y] = [t.transform[4], t.transform[5]]
            const alto = t.height || Math.hypot(t.transform[2], t.transform[3])
            const [x1, y1, x2, y2] = vista.convertToViewportRectangle([x, y, x + t.width, y + alto])
            nuevas.push({
              izquierda: Math.min(x1, x2), arriba: Math.min(y1, y2),
              ancho: Math.abs(x2 - x1), alto: Math.abs(y2 - y1),
            })
          }
        }
      }
      setCajas(nuevas)
    })().catch(() => {})
    return () => { vivo = false }
  }, [documento, paginaActual, anchoDisponible, resaltado, textos])

  // Con la cita resaltada, el visor baja hasta ella.
  useEffect(() => {
    const primera = cajas[0]
    const elemento = marco.current
    if (!primera || !elemento || typeof elemento.scrollTo !== "function") return
    elemento.scrollTo({ top: Math.max(0, primera.arriba - 80), behavior: "smooth" })
  }, [cajas])

  if (error) return <p className="p-4 text-sm text-peligro-fuerte">{error}</p>

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 border-b border-slate-100 px-3 py-2 text-xs text-slate-500">
        <button disabled={paginaActual <= 1} onClick={() => setPaginaActual(paginaActual - 1)} className="rounded px-2 py-1 hover:bg-slate-100 disabled:opacity-40">←</button>
        <span>{documento ? `Página ${paginaActual} de ${documento.numPages}` : "Abriendo el PDF…"}</span>
        <button disabled={!documento || paginaActual >= documento.numPages} onClick={() => setPaginaActual(paginaActual + 1)} className="rounded px-2 py-1 hover:bg-slate-100 disabled:opacity-40">→</button>
        <span className="flex-1" />
        {onAmpliar && (
          <button onClick={onAmpliar} className="rounded px-2 py-1 hover:bg-slate-100">{ampliado ? "Reducir" : "Ampliar"}</button>
        )}
      </div>
      {noEncontrada && (
        <p className="bg-aviso-suave px-3 py-1.5 text-xs text-aviso-fuerte">No se ha localizado esta cita en el visor</p>
      )}
      <div ref={marco} className="flex-1 overflow-auto bg-slate-100 p-3">
        <div className="relative mx-auto bg-white shadow" style={{ width: tamano.ancho || undefined, height: tamano.alto || undefined }}>
          <canvas ref={lienzo} />
          {cajas.map((c, i) => (
            <span
              key={i}
              aria-hidden
              className="absolute rounded-sm bg-yellow-300/50 ring-1 ring-yellow-500/60"
              style={{ left: c.izquierda, top: c.arriba, width: c.ancho, height: c.alto }}
            />
          ))}
        </div>
      </div>
    </div>
  )
}
