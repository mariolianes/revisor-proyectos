import type { Registro } from "../../lib/tipos"

export type FiltroDeTarjeta = "proceso" | "revisar" | "incidencias" | "revisada" | null

const TARJETAS: { clave: Exclude<FiltroDeTarjeta, null>; texto: string; icono: string; fondo: string }[] = [
  { clave: "proceso", texto: "Analizándose", icono: "⚙", fondo: "bg-indigo-suave text-indigo" },
  { clave: "revisar", texto: "Por revisar", icono: "✎", fondo: "bg-aviso-suave text-aviso" },
  { clave: "incidencias", texto: "Incidencias", icono: "!", fondo: "bg-peligro-suave text-peligro" },
  { clave: "revisada", texto: "Revisadas", icono: "✓", fondo: "bg-exito-suave text-exito" },
]

export function Resumen({
  resumen, activo, alElegir,
}: {
  resumen: Registro["resumen"]
  activo: FiltroDeTarjeta
  alElegir: (filtro: FiltroDeTarjeta) => void
}) {
  const valor: Record<Exclude<FiltroDeTarjeta, null>, string> = {
    proceso: String(resumen.total_cola),
    revisar: String(resumen.por_revisar),
    incidencias: String(resumen.incidencias),
    revisada: String(resumen.revisadas),
  }
  return (
    <div className="mb-5 grid grid-cols-4 gap-3">
      {TARJETAS.map((t) => (
        <button
          key={t.clave}
          aria-pressed={activo === t.clave}
          onClick={() => alElegir(activo === t.clave ? null : t.clave)}
          className={`flex items-center gap-3 rounded-2xl bg-white p-3.5 text-left shadow-tarjeta transition hover:-translate-y-px ${
            activo === t.clave ? "ring-2 ring-indigo" : ""
          }`}
        >
          <span aria-hidden className={`grid h-10 w-10 place-items-center rounded-xl text-lg font-bold ${t.fondo}`}>{t.icono}</span>
          <span>
            <span className="block text-xs text-slate-500">{t.texto}</span>
            <strong className="font-titulo text-[22px] font-extrabold text-slate-900">{valor[t.clave]}</strong>
          </span>
        </button>
      ))}
    </div>
  )
}
