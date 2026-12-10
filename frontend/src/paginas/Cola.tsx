import { useCallback, useEffect, useState } from "react"

import { ColaDeAnalisis } from "../componentes/ColaDeAnalisis"
import { Tarjeta } from "../componentes/ui/Tarjeta"
import { api } from "../lib/api"
import type { EntregaRegistrada } from "../lib/tipos"

/**
 * La cola de análisis. El vigilante ya manda aquí todo lo que identifica;
 * esta pantalla enseña cómo va y permite lanzar a mano lo que haya quedado
 * listo sin entrar en la cola (lo asignado desde Incidencias, por ejemplo).
 */
export function Cola({ alAbrirFicha }: { alAbrirFicha: (id: string) => void }) {
  const [entregas, setEntregas] = useState<EntregaRegistrada[] | null>(null)

  const cargar = useCallback(async () => {
    try {
      setEntregas(await api.entregas())
    } catch {
      setEntregas([])
    }
  }, [])

  useEffect(() => { void cargar() }, [cargar])

  if (entregas === null) return <p className="text-slate-400">Cargando…</p>
  const listas = entregas.filter(
    (e) => e.estado === "RECIBIDO" && e.marca_admision !== "CONFLICTO_DE_VERSION",
  ).length

  return (
    <Tarjeta className="p-6">
      <ColaDeAnalisis listas={listas} alAvanzar={() => void cargar()} alAbrirFicha={alAbrirFicha} />
      {listas === 0 && (
        <p className="text-sm text-slate-500">
          No hay nada esperando. Lo que dejes en las bandejas se analiza solo, de uno en uno.
        </p>
      )}
    </Tarjeta>
  )
}
