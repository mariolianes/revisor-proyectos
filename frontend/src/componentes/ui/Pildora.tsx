import type { ReactNode } from "react"

export type Tono = "exito" | "aviso" | "peligro" | "proceso" | "neutro"

const ESTILO: Record<Tono, { caja: string; punto: string }> = {
  exito: { caja: "bg-exito-suave text-exito-fuerte", punto: "bg-exito" },
  aviso: { caja: "bg-aviso-suave text-aviso-fuerte", punto: "bg-aviso" },
  peligro: { caja: "bg-peligro-suave text-peligro-fuerte", punto: "bg-peligro" },
  proceso: { caja: "bg-indigo-suave text-indigo-fuerte", punto: "bg-indigo animate-pulse" },
  neutro: { caja: "bg-slate-100 text-slate-600", punto: "bg-slate-400" },
}

/** Un estado con su color: verde hecho, ámbar a revisar, rojo problema,
 *  índigo en marcha. El punto ayuda a quien distingue mal los colores. */
export function Pildora({
  tono, punto = true, children,
}: { tono: Tono; punto?: boolean; children: ReactNode }) {
  const e = ESTILO[tono]
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ${e.caja}`}>
      {punto && <i aria-hidden className={`h-1.5 w-1.5 rounded-full ${e.punto}`} />}
      {children}
    </span>
  )
}
