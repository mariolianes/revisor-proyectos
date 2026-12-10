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
  vista, onCambiar, contadores, cola, plegada = false, onPlegar,
}: {
  vista: Vista
  onCambiar: (vista: Vista) => void
  contadores: { revisar: number; incidencias: number }
  cola: EstadoDeCola | null
  // Plegada deja una tira de iconos: más ancho para la revisión y el PDF.
  plegada?: boolean
  onPlegar?: () => void
}) {
  const enCola = textoDeCola(cola)
  return (
    <aside className={`flex shrink-0 flex-col border-r border-borde bg-white py-5 transition-[width] ${
      plegada ? "w-16 px-2" : "w-60 px-3.5"
    }`}>
      <div className={`mb-6 flex items-center gap-2.5 font-titulo text-[15px] font-extrabold text-slate-900 ${plegada ? "justify-center" : "px-1"}`}>
        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-[10px] bg-indigo text-white">✦</span>
        {!plegada && "Revisor"}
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
              aria-label={plegada ? entrada.texto : undefined}
              title={plegada ? entrada.texto : undefined}
              onClick={() => onCambiar(entrada.clave)}
              className={`relative flex items-center gap-2.5 rounded-[10px] py-2 text-left text-sm transition ${
                plegada ? "justify-center px-0" : "px-3"
              } ${
                activa ? "bg-indigo-suave font-semibold text-indigo-fuerte"
                  : "font-medium text-slate-600 hover:bg-slate-50"
              }`}
            >
              <span aria-hidden className="w-4 text-center text-slate-400">{entrada.icono}</span>
              {!plegada && <span className="flex-1">{entrada.texto}</span>}
              {numero > 0 && (
                <small className={`rounded-full px-2 text-[11px] font-semibold text-white ${
                  plegada ? "absolute -right-0.5 -top-0.5 px-1.5" : ""
                } ${
                  entrada.clave === "incidencias" ? "bg-peligro" : "bg-indigo"
                }`}>
                  {numero}
                </small>
              )}
            </button>
          )
        })}
      </nav>
      <div className="mt-auto flex flex-col gap-3">
      {enCola && (
        <div title={enCola} className="flex items-center gap-2 rounded-xl bg-indigo-suave px-3 py-2.5 text-xs font-semibold text-indigo-fuerte">
          <i aria-hidden className="h-2 w-2 shrink-0 animate-pulse rounded-full bg-indigo" />
          {!plegada && enCola}
        </div>
      )}
      {onPlegar && (
        <button
          onClick={onPlegar}
          aria-label={plegada ? "Mostrar el menú" : "Ocultar el menú"}
          title={plegada ? "Mostrar el menú" : "Ocultar el menú"}
          className="flex items-center justify-center gap-2 rounded-[10px] px-3 py-2 text-xs font-medium text-slate-500 hover:bg-slate-50"
        >
          <span aria-hidden>{plegada ? "»" : "«"}</span>
          {!plegada && "Ocultar menú"}
        </button>
      )}
      </div>
    </aside>
  )
}
