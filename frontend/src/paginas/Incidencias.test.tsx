import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "../lib/api"
import type { Incidencia } from "../lib/tipos"
import { Incidencias } from "./Incidencias"

vi.mock("../lib/api")

const SIN_IDENTIFICAR: Incidencia = {
  huella: "h1", relativa: "AND_ANDALUCIA/E01/PENDIENTES/trabajo_final.pdf",
  comunidad: "AND", fase: "E1", motivo: "No se ha podido saber de quién es.",
  tipo: "sin_identificar", entrega_id: null, codigo_propuesto: null,
  ciclo_propuesto: null, version_propuesta: 1,
}
const CONFLICTO: Incidencia = {
  huella: "h2", relativa: "02_EXPEDIENTES_ALUMNOS/ALU-260002/x.pdf", comunidad: "",
  fase: "E1", motivo: "ALU-260002 tiene más de una versión de E1.",
  tipo: "conflicto_version", entrega_id: "e-2", codigo_propuesto: null,
  ciclo_propuesto: null, version_propuesta: null,
}
const REGISTRO = {
  filas: [{
    student_id: "ALU-260001", nombre: "Ana Ejemplo Prueba", ccaa: "AND",
    centro: "AND-MAL-01", ciclo: "AYF", fases: { E1: null, E2: null, E3: null, FINAL: null },
  }],
  resumen: { analizandose: null, total_cola: 0, por_revisar: 0, incidencias: 2, revisadas: 0, sin_entregar: 1 },
  avance: [],
}

describe("Incidencias", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.incidencias).mockResolvedValue([SIN_IDENTIFICAR, CONFLICTO])
    vi.mocked(api.registro).mockResolvedValue(REGISTRO)
    vi.mocked(api.descartarIncidencia).mockResolvedValue(undefined)
  })

  it("asignar a mano confirma y encola", async () => {
    vi.mocked(api.confirmar).mockResolvedValue({} as never)
    vi.mocked(api.lanzarCola).mockResolvedValue({} as never)
    render(<Incidencias alAbrirFicha={() => {}} />)

    await userEvent.type(await screen.findByPlaceholderText(/buscar alumno/i), "ana ejem")
    await userEvent.click(screen.getByRole("button", { name: /ana ejemplo prueba/i }))
    await userEvent.click(screen.getByRole("button", { name: /asignar y analizar/i }))

    await waitFor(() => expect(api.lanzarCola).toHaveBeenCalledWith(true))
    expect(api.confirmar).toHaveBeenCalledWith({
      nombre_archivo: SIN_IDENTIFICAR.relativa, codigo_alumno: "ALU-260001",
      ciclo: "AYF", fase: "E1", version: 1, modalidad: null,
    })
  })

  it("descartar la quita", async () => {
    render(<Incidencias alAbrirFicha={() => {}} />)
    await screen.findByText(/trabajo_final\.pdf/)

    vi.mocked(api.incidencias).mockResolvedValue([CONFLICTO])
    await userEvent.click(screen.getAllByRole("button", { name: /descartar/i })[0])

    expect(api.descartarIncidencia).toHaveBeenCalledWith("h1")
    await waitFor(() => expect(screen.queryByText(/trabajo_final\.pdf/)).not.toBeInTheDocument())
  })

  it("el conflicto lleva a elegir versión", async () => {
    const alAbrirFicha = vi.fn()
    render(<Incidencias alAbrirFicha={alAbrirFicha} />)

    await userEvent.click(await screen.findByRole("button", { name: /elegir la versión/i }))

    expect(alAbrirFicha).toHaveBeenCalledWith("e-2")
  })

  it("sin incidencias lo dice", async () => {
    vi.mocked(api.incidencias).mockResolvedValue([])
    render(<Incidencias alAbrirFicha={() => {}} />)

    expect(await screen.findByText(/no hay nada que resolver/i)).toBeInTheDocument()
  })
})
