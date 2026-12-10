import { describe, expect, it } from "vitest"

import { escalaParaAncho } from "./escalaPdf"

describe("escalaParaAncho", () => {
  it("la página ocupa el ancho disponible", () => {
    expect(escalaParaAncho(1200, 600)).toBe(2)
    expect(escalaParaAncho(450, 600)).toBe(0.75)
  })

  it("sin medida todavía usa la escala de siempre", () => {
    expect(escalaParaAncho(0, 600)).toBe(1.1)
    expect(escalaParaAncho(800, 0)).toBe(1.1)
  })

  it("no baja de lo legible ni sube sin límite", () => {
    expect(escalaParaAncho(100, 600)).toBe(0.5)
    expect(escalaParaAncho(5000, 600)).toBe(3)
  })
})
