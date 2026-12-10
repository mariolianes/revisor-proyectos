import { useCallback, useEffect, useState } from "react"

import { api } from "../lib/api"
import type { EstadoDeCola } from "../lib/tipos"

interface Props {
  /** Cuántas entregas están listas para analizar ahora mismo. */
  listas: number
  /** Se llama cada vez que la cola termina un análisis, para refrescar la lista. */
  alAvanzar: () => void
  alAbrirFicha: (id: string) => void
}

/**
 * La cola de análisis (`backend/api/cola.py`).
 *
 * El docente confirma cada trabajo uno a uno, y desde aquí manda analizar
 * todas las confirmadas de una vez: el programa las envía al motor de una en
 * una. La pregunta de protección de datos se hace igual que en la ficha,
 * una vez para la cola entera, antes de que salga nada.
 */
export function ColaDeAnalisis({ listas, alAvanzar, alAbrirFicha }: Props) {
  const [estado, setEstado] = useState<EstadoDeCola | null>(null)
  const [aviso, setAviso] = useState("")
  const [error, setError] = useState("")
  const [enviando, setEnviando] = useState(false)

  const consultar = useCallback(async () => {
    try {
      setEstado(await api.cola())
    } catch {
      // Sin cola que consultar no hay nada que pintar; la bandeja ya avisa
      // si el servidor no responde.
    }
  }, [])

  useEffect(() => { void consultar() }, [consultar])

  const hechas = estado?.resultados.length ?? 0
  useEffect(() => {
    if (!estado?.en_marcha) return
    const temporizador = setInterval(() => { void consultar() }, 3000)
    return () => clearInterval(temporizador)
  }, [estado?.en_marcha, consultar])

  // Cada análisis terminado cambia la lista de entregas: se refresca.
  useEffect(() => {
    if (hechas > 0) alAvanzar()
  }, [hechas, alAvanzar])

  async function lanzar(confirmo = false) {
    setEnviando(true)
    setError("")
    try {
      setEstado(await api.lanzarCola(confirmo))
      setAviso("")
    } catch (fallo) {
      const codigo = (fallo as { estado?: number }).estado
      const mensaje = fallo instanceof Error ? fallo.message : String(fallo)
      if (codigo === 428) {
        setAviso(mensaje)
      } else {
        setError(mensaje)
      }
    } finally {
      setEnviando(false)
    }
  }

  async function parar() {
    try {
      setEstado(await api.pararCola())
    } catch (fallo) {
      setError(fallo instanceof Error ? fallo.message : String(fallo))
    }
  }

  const enMarcha = estado?.en_marcha ?? false
  const fallidas = estado?.resultados.filter((r) => !r.correcto) ?? []

  if (!enMarcha && listas === 0 && hechas === 0) return null

  return (
    <section className="mb-12">
      <h2 className="mb-4 text-[12px] uppercase tracking-[0.12em] text-gris">
        Cola de análisis
      </h2>

      {error && (
        <p className="mb-4 max-w-lectura text-[13px] text-tinta">{error}</p>
      )}

      {aviso ? (
        <div className="max-w-lectura">
          <p className="mb-4 text-[13px] senal">{aviso}</p>
          <div className="flex gap-3">
            <button
              onClick={() => void lanzar(true)}
              disabled={enviando}
              className="px-4 py-2 text-[13px] rounded-xl bg-indigo font-semibold text-white shadow-boton disabled:opacity-30"
            >
              {enviando ? "Enviando…" : "Sí, enviarlas al proveedor"}
            </button>
            <button
              onClick={() => setAviso("")}
              disabled={enviando}
              className="px-4 py-2 text-[13px] border border-tinta disabled:opacity-30"
            >
              Cancelar
            </button>
          </div>
        </div>
      ) : enMarcha && estado ? (
        <div className="max-w-lectura">
          <p className="mb-2 text-[15px]">
            Analizando {Math.min(hechas + 1, estado.total)} de {estado.total}
            {estado.actual_codigo ? ` · ${estado.actual_codigo}` : ""}
          </p>
          <p className="mb-4 text-[13px] text-gris">
            Cada trabajo tarda entre uno y tres minutos. Puedes seguir
            revisando los que ya están analizados mientras tanto; no cierres
            la ventana negra del programa.
          </p>
          <button
            onClick={() => void parar()}
            className="px-4 py-2 text-[13px] border border-tinta"
          >
            Parar después del actual
          </button>
        </div>
      ) : (
        <div className="max-w-lectura">
          {estado && hechas > 0 && (
            <p className="mb-4 text-[13px] text-gris">
              Última cola: {hechas - fallidas.length} analizadas
              {fallidas.length > 0 ? `, ${fallidas.length} con fallo` : ""}.
            </p>
          )}
          {listas > 0 && (
            <button
              onClick={() => void lanzar()}
              disabled={enviando}
              className="px-4 py-2 text-[13px] rounded-xl bg-indigo font-semibold text-white shadow-boton disabled:opacity-30"
            >
              Analizar {listas === 1 ? "la entrega lista" : `las ${listas} entregas listas`}
            </button>
          )}
        </div>
      )}

      {fallidas.length > 0 && (
        <ol className="mt-6 regla-fina">
          {fallidas.map((r) => (
            <li key={r.id} className="border-b border-grisclaro py-3 px-1">
              <button
                onClick={() => alAbrirFicha(r.id)}
                className="text-left w-full"
              >
                <span className="block text-[14px]">
                  {r.codigo_alumno} · {r.fase} · <span className="senal">no se ha analizado</span>
                </span>
                <span className="block mt-1 text-[12px] text-gris">{r.mensaje}</span>
              </button>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
