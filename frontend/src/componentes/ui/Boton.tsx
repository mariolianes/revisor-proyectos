import type { ButtonHTMLAttributes } from "react"

type Variante = "principal" | "secundario" | "peligro" | "fantasma"

const ESTILO: Record<Variante, string> = {
  principal: "bg-indigo text-white shadow-boton hover:bg-indigo-fuerte",
  secundario: "bg-white text-slate-700 border border-borde hover:bg-slate-50",
  peligro: "bg-white text-peligro-fuerte border border-peligro/30 hover:bg-peligro-suave",
  fantasma: "text-slate-600 hover:bg-slate-100",
}

export function Boton({
  variante = "principal", className = "", ...resto
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante }) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-3.5 py-2 text-sm font-semibold transition disabled:opacity-50 disabled:cursor-not-allowed ${ESTILO[variante]} ${className}`}
      {...resto}
    />
  )
}
