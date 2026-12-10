/**
 * La escala a la que se pinta una página del PDF para que quepa entera a lo
 * ancho de su columna. La columna cambia al plegar el menú o al ampliar el
 * visor; la página la sigue.
 */

const ESCALA_SIN_MEDIDA = 1.1
const ESCALA_MINIMA = 0.5
const ESCALA_MAXIMA = 3

export function escalaParaAncho(anchoDisponible: number, anchoDePagina: number): number {
  if (anchoDisponible <= 0 || anchoDePagina <= 0) return ESCALA_SIN_MEDIDA
  const escala = anchoDisponible / anchoDePagina
  return Math.min(ESCALA_MAXIMA, Math.max(ESCALA_MINIMA, escala))
}
