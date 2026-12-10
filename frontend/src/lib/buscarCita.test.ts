import { describe, expect, it } from "vitest"

import { buscarCita, normalizarTexto } from "./buscarCita"

describe("buscarCita", () => {
  it("encuentra con saltos de línea y espacios de más", () => {
    const paginas = ["Portada", "El objetivo del\nproyecto   es medir el impacto."]

    expect(buscarCita(paginas, "objetivo del proyecto es medir")).toMatchObject({ pagina: 2 })
  })

  it("encuentra con guion de corte", () => {
    const paginas = ["La imple-\nmentación se hizo en dos fases."]

    const r = buscarCita(paginas, "La implementación se hizo")

    expect(r).not.toBeNull()
    expect(r!.pagina).toBe(1)
    expect(r!.inicio).toBe(0)
  })

  it("encuentra con comillas tipográficas", () => {
    expect(buscarCita(["Dijo «hola» y “adiós”."], 'Dijo "hola" y "adiós"')).toMatchObject({ pagina: 1 })
  })

  it("si la cita entera no está, prueba con sus primeras doce palabras", () => {
    const paginas = ["uno dos tres cuatro cinco seis siete ocho nueve diez once doce y aquí sigue otra cosa"]

    expect(buscarCita(paginas, "uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce")).toMatchObject({ pagina: 1 })
  })

  it("encuentra aunque pdf.js separe la puntuación en otro trozo", () => {
    // Visto con un PDF de Word: «Mancha» y «,» llegan como trozos distintos y
    // al unirlos con espacio queda «Mancha ,».
    const paginas = ["Sectoriales de Castilla-La Mancha , el cooperativismo ( regional ) tiene peso ."]
    expect(buscarCita(paginas, "Castilla-La Mancha, el cooperativismo (regional) tiene peso.")).not.toBeNull()
  })

  it("devuelve null si no está", () => {
    expect(buscarCita(["Nada que ver"], "una frase inventada")).toBeNull()
  })

  it("normalizar es idempotente", () => {
    const una = normalizarTexto("«Hola»  imple-\nmento")
    expect(normalizarTexto(una)).toBe(una)
  })
})
