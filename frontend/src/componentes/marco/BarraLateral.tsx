import type { EstadoDeCola } from "../../lib/tipos"

export type Vista =
  | "registro" | "revisar" | "incidencias" | "cola"
  | "alumnos" | "informes" | "criterios" | "estado"

const ENTRADAS: { clave: Vista; texto: string; icono: string }[] = [
  { clave: "registro", texto: "Registro", icono: "▦" },
  { clave: "revisar", texto: "Por revisar", icono: "✎" },
  { clave: "incidencias", texto: "Incidencias", icono: "!" },
  { clave: "cola", texto: "Cola de análisis", icono: "↻" },
  { clave: "alumnos", texto: "Alumnos", icono: "☺" },
  { clave: "informes", texto: "Informes por centro", icono: "▤" },
  { clave: "criterios", texto: "Criterios", icono: "§" },
  { clave: "estado", texto: "Estado", icono: "◎" },
]

export function textoDeCola(cola: EstadoDeCola | null): string | null {
  if (!cola || !cola.en_marcha || cola.total === 0) return null
  const hechas = cola.resultados.length + (cola.actual ? 1 : 0)
  return `Analizando ${Math.min(hechas, cola.total)} de ${cola.total}`
}

export function BarraLateral({
  vista, onCambiar, contadores, cola,
}: {
  vista: Vista
  onCambiar: (vista: Vista) => void
  contadores: { revisar: number; incidencias: number }
  cola: EstadoDeCola | null
}) {
  const enCola = textoDeCola(cola)
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-borde bg-white px-3.5 py-5">
      <div className="mb-6 flex items-center gap-2.5 px-1 font-titulo text-[15px] font-extrabold text-slate-900">
        <span className="grid h-8 w-8 place-items-center rounded-[10px] bg-indigo text-white">✦</span>
        Revisor
      </div>
      <nav className="flex flex-col gap-0.5">
        {ENTRADAS.map((entrada) => {
          const activa = entrada.clave === vista
          const numero =
            entrada.clave === "revisar" ? contadores.revisar
              : entrada.clave === "incidencias" ? contadores.incidencias : 0
          return (
            <button
              key={entrada.clave}
              aria-current={activa ? "page" : undefined}
              onClick={() => onCambiar(entrada.clave)}
              className={`flex items-center gap-2.5 rounded-[10px] px-3 py-2 text-left text-sm transition ${
                activa ? "bg-indigo-suave font-semibold text-indigo-fuerte"
                  : "font-medium text-slate-600 hover:bg-slate-50"
              }`}
            >
              <span aria-hidden className="w-4 text-center text-slate-400">{entrada.icono}</span>
              <span className="flex-1">{entrada.texto}</span>
              {numero > 0 && (
                <small className={`rounded-full px-2 text-[11px] font-semibold text-white ${
                  entrada.clave === "incidencias" ? "bg-peligro" : "bg-indigo"
                }`}>
                  {numero}
                </small>
              )}
            </button>
          )
        })}
      </nav>
      {enCola && (
        <div className="mt-auto flex items-center gap-2 rounded-xl bg-indigo-suave px-3 py-2.5 text-xs font-semibold text-indigo-fuerte">
          <i aria-hidden className="h-2 w-2 animate-pulse rounded-full bg-indigo" />
          {enCola}
        </div>
      )}
    </aside>
  )
}
