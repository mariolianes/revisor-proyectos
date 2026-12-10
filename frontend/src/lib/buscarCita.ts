/**
 * Encontrar en el texto del PDF la cita que el análisis da como evidencia.
 *
 * El texto que extrae pdf.js no es exactamente el que vio el motor: cambian
 * los saltos de línea, las palabras partidas con guion al final de línea y
 * las comillas. Se normalizan los dos lados igual antes de comparar.
 */

export function normalizarTexto(texto: string): string {
  return texto
    .normalize("NFKC")
    .replace(/[«»“”„‟]/g, '"')
    .replace(/[‘’‚‛]/g, "'")
    // Palabra partida al final de línea: «imple-\nmentación».
    .replace(/(\p{L})[-‐]\s+(\p{L})/gu, "$1$2")
    .replace(/\s+/g, " ")
    // pdf.js puede dar la puntuación en un trozo aparte, y al unir trozos
    // con espacio queda «Mancha ,»: fuera el espacio junto a la puntuación.
    .replace(/ ([,.;:!?)\]])/g, "$1")
    .replace(/([(\[¿¡]) /g, "$1")
    .trim()
    .toLowerCase()
}

export interface CitaEncontrada {
  // Empieza en 1, como las páginas que ve el docente.
  pagina: number
  // Posiciones en el texto normalizado de esa página.
  inicio: number
  fin: number
}

const PALABRAS_DE_RESPALDO = 12

export function buscarCita(paginas: string[], cita: string): CitaEncontrada | null {
  const buscada = normalizarTexto(cita)
  if (!buscada) return null
  const normalizadas = paginas.map(normalizarTexto)
  const intentos = [buscada]
  const corta = buscada.split(" ").slice(0, PALABRAS_DE_RESPALDO).join(" ")
  if (corta !== buscada) intentos.push(corta)
  for (const intento of intentos) {
    for (let i = 0; i < normalizadas.length; i++) {
      const inicio = normalizadas[i].indexOf(intento)
      if (inicio >= 0) return { pagina: i + 1, inicio, fin: inicio + intento.length }
    }
  }
  return null
}
