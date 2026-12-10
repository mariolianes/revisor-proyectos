import { render, screen } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "../lib/api"
import { Cola } from "./Cola"

vi.mock("../lib/api")

const base = {
  codigo_alumno: "ALU-260001", ciclo: "AYF", fase: "E1", version: 1,
  nombre_archivo: "x.pdf", huella: "a".repeat(64), recibida_en: "2026-12-10T10:00:00",
  motivo_bloqueo: null, version_criterios: "v2026-2027", modalidad: null,
}

describe("Cola", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.cola).mockResolvedValue({
      en_marcha: false, actual: null, actual_codigo: null, pendientes: 0, total: 0, resultados: [],
    })
  })

  it("cuenta las recibidas sin conflicto como listas para analizar", async () => {
    vi.mocked(api.entregas).mockResolvedValue([
      { ...base, id: "a", estado: "RECIBIDO", marca_admision: null },
      { ...base, id: "b", estado: "RECIBIDO", marca_admision: "CONFLICTO_DE_VERSION" },
      { ...base, id: "c", estado: "ANALIZADO", marca_admision: null },
    ] as never)
    render(<Cola alAbrirFicha={() => {}} />)

    expect(await screen.findByRole("button", { name: /analizar la entrega lista/i })).toBeInTheDocument()
  })

  it("sin nada pendiente lo dice", async () => {
    vi.mocked(api.entregas).mockResolvedValue([])
    render(<Cola alAbrirFicha={() => {}} />)

    expect(await screen.findByText(/no hay nada esperando/i)).toBeInTheDocument()
  })
})
