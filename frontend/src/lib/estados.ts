import type { Tono } from "../componentes/ui/Pildora"
import type { EstadoEnFase } from "./tipos"

export const POR_REVISAR = new Set(["ANALIZADO", "BORRADORES_GENERADOS", "EN_REVISION_DOCENTE"])
export const REVISADAS = new Set(["APROBADO", "COMUNICADO"])

export const COMUNIDADES: Record<string, string> = {
  AND: "Andalucía", MAD: "Comunidad de Madrid", CAN: "Canarias",
  MUR: "Región de Murcia", ARA: "Aragón", EXT: "Extremadura",
}

const SEMAFORO: Record<string, { tono: Tono; texto: string }> = {
  VERDE: { tono: "exito", texto: "Verde" },
  AMBAR: { tono: "aviso", texto: "Ámbar" },
  ROJO: { tono: "peligro", texto: "Rojo" },
  GRIS: { tono: "neutro", texto: "Gris" },
}

export type Categoria = "revisar" | "revisada" | "proceso" | "problema" | "recibida" | "sin_entregar"

export interface Celda {
  tono: Tono
  texto: string
  categoria: Categoria
  // Si tiene análisis que revisar o ya revisado: se abre en la revisión.
  analizada: boolean
}

/** Cómo se enseña el estado de una entrega en una celda o en una lista. */
export function celda(e: EstadoEnFase | null): Celda {
  if (e === null) return { tono: "neutro", texto: "Sin entregar", categoria: "sin_entregar", analizada: false }
  if (e.en_cola) return { tono: "proceso", texto: "Analizando", categoria: "proceso", analizada: false }
  if (e.estado === "BLOQUEADO") return { tono: "peligro", texto: "Bloqueada", categoria: "problema", analizada: false }
  if (REVISADAS.has(e.estado)) {
    // Cerrada: se abre su ficha, que dice dónde ha quedado cada cosa y
    // permite marcarla como devuelta; ya no hay revisión pendiente.
    const s = SEMAFORO[e.semaforo_final ?? e.semaforo_propuesto ?? "GRIS"] ?? SEMAFORO.GRIS
    const texto = e.estado === "COMUNICADO" ? "devuelta" : "revisada"
    return { tono: s.tono, texto: `${s.texto} · ${texto}`, categoria: "revisada", analizada: false }
  }
  if (POR_REVISAR.has(e.estado)) {
    const s = SEMAFORO[e.semaforo_propuesto ?? "GRIS"] ?? SEMAFORO.GRIS
    return { tono: s.tono, texto: `${s.texto} · revisar`, categoria: "revisar", analizada: true }
  }
  return { tono: "neutro", texto: "Recibida", categoria: "recibida", analizada: false }
}

/** Para buscar sin que importen tildes ni mayúsculas. */
export function normalizar(texto: string): string {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
}
