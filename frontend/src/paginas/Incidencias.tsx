import { useCallback, useEffect, useState } from "react"

import { Boton } from "../componentes/ui/Boton"
import { Pildora } from "../componentes/ui/Pildora"
import type { Tono } from "../componentes/ui/Pildora"
import { Tarjeta } from "../componentes/ui/Tarjeta"
import { api } from "../lib/api"
import { normalizar } from "../lib/estados"
import type { FilaDeRegistro, Incidencia, TipoDeIncidencia } from "../lib/tipos"

const GRUPOS: { tipo: TipoDeIncidencia; titulo: string; tono: Tono; ayuda: string }[] = [
  {
    tipo: "sin_identificar", titulo: "No se sabe de quién es", tono: "aviso",
    ayuda: "El nombre del archivo no coincide con nadie del listado, o coincide con más de un alumno. Dime de quién es.",
  },
  {
    tipo: "conflicto_version", titulo: "Versión repetida", tono: "aviso",
    ayuda: "El alumno ya tenía una entrega de esta fase. Elige cuál vale antes de analizarla.",
  },
  {
    tipo: "no_admisible", titulo: "No se puede admitir", tono: "peligro",
    ayuda: "Formato o tamaño que el programa no acepta. Pide al alumno que lo entregue en PDF.",
  },
  {
    tipo: "analisis_fallido", titulo: "El análisis falló", tono: "peligro",
    ayuda: "Se puede volver a intentar.",
  },
  {
    tipo: "bloqueada", titulo: "Bloqueadas", tono: "peligro",
    ayuda: "No se ha podido leer el archivo.",
  },
]

function nombreDelArchivo(relativa: string): string {
  return relativa.split("/").pop() ?? relativa
}

function Asignar({
  incidencia, filas, alHecho,
}: { incidencia: Incidencia; filas: FilaDeRegistro[]; alHecho: () => void }) {
  const [busqueda, setBusqueda] = useState("")
  const [codigo, setCodigo] = useState(incidencia.codigo_propuesto ?? "")
  const [ciclo, setCiclo] = useState(incidencia.ciclo_propuesto ?? "")
  const [error, setError] = useState("")
  const [enviando, setEnviando] = useState(false)

  const texto = normalizar(busqueda.trim())
  const candidatos = texto.length < 2 ? [] : filas
    .filter((f) => (!incidencia.comunidad || f.ccaa === incidencia.comunidad)
      && normalizar(`${f.nombre} ${f.student_id}`).includes(texto))
    .slice(0, 5)

  async function asignar() {
    setEnviando(true)
    setError("")
    try {
      await api.confirmar({
        nombre_archivo: incidencia.relativa, codigo_alumno: codigo.trim(),
        ciclo: ciclo.trim(), fase: incidencia.fase,
        version: incidencia.version_propuesta ?? 1, modalidad: null,
      })
      await api.lanzarCola(true)
      alHecho()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setEnviando(false)
    }
  }

  return (
    <div className="mt-3 rounded-xl bg-slate-50 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <input
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
          placeholder="Buscar alumno por nombre o código"
          className="min-w-[220px] flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
        />
        <input
          aria-label="Código del alumno"
          value={codigo}
          onChange={(e) => setCodigo(e.target.value)}
          placeholder="ALU-…"
          className="w-32 rounded-lg border border-slate-200 px-3 py-1.5 font-mono text-sm"
        />
        <input
          aria-label="Ciclo"
          value={ciclo}
          onChange={(e) => setCiclo(e.target.value)}
          placeholder="Ciclo"
          className="w-20 rounded-lg border border-slate-200 px-3 py-1.5 text-sm"
        />
        <span className="text-sm text-slate-500">Fase {incidencia.fase}</span>
        <Boton disabled={!codigo.trim() || !ciclo.trim() || enviando} onClick={() => void asignar()}>
          {enviando ? "Asignando…" : "Asignar y analizar"}
        </Boton>
      </div>
      {candidatos.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {candidatos.map((f) => (
            <button
              key={f.student_id}
              onClick={() => { setCodigo(f.student_id); setCiclo(f.ciclo); setBusqueda("") }}
              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs hover:border-indigo"
            >
              {f.nombre || f.student_id} <span className="font-mono text-slate-400">{f.student_id} · {f.ciclo}</span>
            </button>
          ))}
        </div>
      )}
      {error && <p className="mt-2 text-sm text-peligro-fuerte">{error}</p>}
    </div>
  )
}

/** Lo que el vigilante no ha podido resolver solo, para que lo decida el docente. */
export function Incidencias({ alAbrirFicha }: { alAbrirFicha: (entregaId: string) => void }) {
  const [incidencias, setIncidencias] = useState<Incidencia[] | null>(null)
  const [filas, setFilas] = useState<FilaDeRegistro[]>([])
  const [error, setError] = useState("")

  const cargar = useCallback(async () => {
    try {
      setIncidencias(await api.incidencias())
      setError("")
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [])

  useEffect(() => {
    void cargar()
    api.registro("E1").then((r) => setFilas(r?.filas ?? [])).catch(() => {})
    const reloj = setInterval(() => void cargar(), 10000)
    return () => clearInterval(reloj)
  }, [cargar])

  async function descartar(huella: string) {
    try {
      await api.descartarIncidencia(huella)
      await cargar()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  async function reintentar() {
    try {
      await api.lanzarCola(true)
      await cargar()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  if (error && !incidencias) return <p className="text-peligro-fuerte">{error}</p>
  if (!incidencias) return <p className="text-slate-400">Cargando…</p>
  if (incidencias.length === 0) {
    return (
      <Tarjeta className="p-10 text-center">
        <p className="font-titulo text-lg font-bold text-slate-800">No hay nada que resolver</p>
        <p className="mt-1 text-sm text-slate-500">Todo lo que ha llegado a las bandejas se ha identificado solo.</p>
      </Tarjeta>
    )
  }

  return (
    <div className="space-y-6">
      {error && <p className="text-sm text-peligro-fuerte">{error}</p>}
      {GRUPOS.map((grupo) => {
        const delGrupo = incidencias.filter((i) => i.tipo === grupo.tipo)
        if (delGrupo.length === 0) return null
        return (
          <section key={grupo.tipo}>
            <div className="mb-2 flex items-center gap-2">
              <h2 className="font-titulo text-base font-bold text-slate-800">{grupo.titulo}</h2>
              <Pildora tono={grupo.tono}>{delGrupo.length}</Pildora>
            </div>
            <p className="mb-3 text-sm text-slate-500">{grupo.ayuda}</p>
            <div className="space-y-3">
              {delGrupo.map((i) => (
                <Tarjeta key={`${i.tipo}-${i.huella ?? i.relativa}`} className="p-4">
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0">
                      <p className="truncate font-medium text-slate-800" title={i.relativa}>{nombreDelArchivo(i.relativa)}</p>
                      <p className="mt-0.5 text-sm text-slate-500">{i.motivo}</p>
                    </div>
                    <div className="flex shrink-0 gap-2">
                      {i.tipo === "conflicto_version" && i.entrega_id && (
                        <Boton variante="secundario" onClick={() => alAbrirFicha(i.entrega_id!)}>Elegir la versión</Boton>
                      )}
                      {i.tipo === "analisis_fallido" && (
                        <Boton variante="secundario" onClick={() => void reintentar()}>Reintentar</Boton>
                      )}
                      {i.huella && (
                        <Boton variante="fantasma" onClick={() => void descartar(i.huella!)}>Descartar</Boton>
                      )}
                    </div>
                  </div>
                  {i.tipo === "sin_identificar" && (
                    <Asignar incidencia={i} filas={filas} alHecho={() => void cargar()} />
                  )}
                </Tarjeta>
              ))}
            </div>
          </section>
        )
      })}
    </div>
  )
}
