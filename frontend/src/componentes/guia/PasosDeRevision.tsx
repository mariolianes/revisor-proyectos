/**
 * Los pasos de una revisión, con el que toca resaltado. Marcos no tiene que
 * adivinar qué falta: lo dice la pantalla (§16.10: acepta, modifica o
 * descarta observaciones, ajusta y personaliza el tono; §16.11: cierre).
 */
export const PASOS = [
  "Lee cada observación. Pulsa su cita para verla en el trabajo, a la derecha.",
  "Acepta, edita o descarta cada observación.",
  "Revisa la devolución: es el texto que recibirá el alumno. Ajústalo a tu tono.",
  "Elige el semáforo final.",
  "Pulsa «Confirmar y siguiente»: se guarda la versión aprobada en la carpeta del alumno.",
]

export function PasosDeRevision({ semaforoElegido }: { semaforoElegido: boolean }) {
  // Lo que se puede saber con certeza: si falta el semáforo, ese es el paso
  // que frena; con él elegido, solo queda confirmar.
  const actual = semaforoElegido ? 4 : 3
  return (
    <ol aria-label="Pasos de la revisión" className="mb-6 space-y-1 rounded-xl bg-indigo-suave/60 p-3 text-[12.5px]">
      {PASOS.map((texto, i) => (
        <li
          key={i}
          aria-current={i === actual ? "step" : undefined}
          className={`flex gap-2 ${i === actual ? "font-semibold text-indigo-fuerte" : "text-slate-600"}`}
        >
          <span className={`grid h-5 w-5 shrink-0 place-items-center rounded-full text-[11px] ${
            i === actual ? "bg-indigo text-white" : "bg-white text-slate-500"
          }`}>{i + 1}</span>
          <span>{texto}{i === actual && <span className="ml-1">← ahora</span>}</span>
        </li>
      ))}
    </ol>
  )
}
