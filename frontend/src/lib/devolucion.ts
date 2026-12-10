import type { Devolucion } from "./tipos"

/**
 * El texto de la devolución tal como se pega en el Aula Virtual (D-004). La
 * misma forma que `texto_de_la_devolucion` en `backend/salidas/documentos.py`.
 */
export function textoDeLaDevolucion(d: Devolucion): string {
  const lineas: string[] = [d.apertura, ""]
  if (d.fortalezas.length) lineas.push(...d.fortalezas.map((f) => `- ${f}`), "")
  if (d.acciones.length) lineas.push(...d.acciones.map((a) => `- ${a}`), "")
  lineas.push(d.cierre)
  return lineas.join("\n").trim()
}

export async function copiar(texto: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(texto)
    return true
  } catch {
    return false
  }
}
