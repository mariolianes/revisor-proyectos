import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { PELDANOS, RailDeProceso } from "./RailDeProceso"

describe("RailDeProceso", () => {
  it("enseña los peldaños del recorrido, en orden", () => {
    render(<RailDeProceso estado="RECIBIDO" />)

    const textos = screen
      .getAllByRole("listitem")
      .map((li) => li.textContent?.trim())

    expect(textos).toEqual([
      "Recibida (está aquí)", "Analizada", "Con borrador", "En revisión",
      "Aprobada", "Devuelta al alumno",
    ])
  })

  it("marca dónde está la entrega", () => {
    render(<RailDeProceso estado="ANALIZADO" />)

    expect(screen.getByText(/está aquí/)).toBeInTheDocument()
    expect(screen.getByText("Analizada").textContent).toContain("está aquí")
  })

  it("una entrega bloqueada no ocupa ningún peldaño", () => {
    render(<RailDeProceso estado="BLOQUEADO" />)

    // Ni «Bloqueada» entre dos peldaños -daría a entender que toda entrega
    // pasa por ahí- ni un «está aquí» en ninguno de los cinco.
    expect(screen.queryByText(/está aquí/)).not.toBeInTheDocument()
    expect(screen.getByText(/Fuera del recorrido/)).toBeInTheDocument()
  })

  it("no repite el motivo del bloqueo", () => {
    // La ficha ya lo dice entero. Verlo dos veces en la misma pantalla hace
    // dudar de si son dos problemas distintos.
    render(<RailDeProceso estado="BLOQUEADO" />)

    expect(screen.getByText(/Fuera del recorrido/).textContent).toBe(
      "Fuera del recorrido: bloqueada."
    )
  })

  it("el recorrido acaba en COMUNICADO, como el §16.1 (D-004)", () => {
    expect(PELDANOS.at(-1)).toEqual({ estado: "COMUNICADO", texto: "Devuelta al alumno" })
  })

  it("un estado que no está en el recorrido no marca nada", () => {
    render(<RailDeProceso estado="INVENTADO" />)

    expect(screen.queryByText(/está aquí/)).not.toBeInTheDocument()
  })

  it("el recorrido no incluye BLOQUEADO como peldaño", () => {
    expect(PELDANOS.map((p) => p.estado)).not.toContain("BLOQUEADO")
  })
})
