import { useEffect, useState } from "react"

import { api } from "../../lib/api"
import type { ArchivosDeLaEntrega, ClaseDeArchivo } from "../../lib/tipos"

const ETIQUETA: Record<ClaseDeArchivo, string> = {
  original: "Trabajo del alumno (original)",
  informe_borrador: "Informe interno · borrador del sistema",
  devolucion_borrador: "Devolución · borrador del sistema",
  informe_aprobado: "Informe interno · versión aprobada",
  devolucion_aprobada: "Devolución · versión aprobada",
}

/**
 * Dónde ha quedado cada cosa de una entrega, con la ruta completa del equipo
 * y un botón que abre la carpeta. Es la respuesta a «¿y ahora dónde está?»
 * (maestro §15.2: la carpeta de la entrega guarda entrada, borradores y
 * versión aprobada).
 */
export function DondeEsta({ id, refresco = 0 }: { id: string; refresco?: number }) {
  const [datos, setDatos] = useState<ArchivosDeLaEntrega | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    let vivo = true
    api.archivos(id)
      .then((d) => { if (vivo) setDatos(d) })
      .catch((e) => { if (vivo) setError(e instanceof Error ? e.message : String(e)) })
    return () => { vivo = false }
  }, [id, refresco])

  if (error) return <p className="text-sm text-peligro-fuerte">{error}</p>
  if (!datos) return <p className="text-sm text-slate-400">Buscando los archivos…</p>
  if (!datos.carpeta) {
    return (
      <p className="text-sm text-slate-600">
        Esta entrega no está archivada en el expediente del alumno: el informe
        y la devolución están guardados en el programa, pero no en una carpeta.
      </p>
    )
  }
  return (
    <div className="space-y-3 text-sm">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Carpeta de esta entrega</p>
        <p className="mt-0.5 select-all break-all font-mono text-[12px] text-slate-800">{datos.carpeta}</p>
      </div>
      <ul className="space-y-1.5">
        {datos.archivos.map((a) => (
          <li key={a.ruta}>
            <span className="font-medium text-slate-800">{ETIQUETA[a.clase]}</span>
            <span className="block select-all break-all font-mono text-[11.5px] text-slate-500">{a.ruta}</span>
          </li>
        ))}
      </ul>
      <button
        onClick={() => void api.abrirCarpeta(id).catch((e) => setError(e instanceof Error ? e.message : String(e)))}
        className="rounded-xl border border-indigo px-3 py-1.5 text-[13px] font-semibold text-indigo-fuerte hover:bg-indigo-suave"
      >
        Abrir la carpeta
      </button>
    </div>
  )
}
