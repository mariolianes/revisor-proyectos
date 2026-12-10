import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "../lib/api"
import { ColaDeAnalisis } from "./ColaDeAnalisis"

vi.mock("../lib/api")

const PARADA = {
  en_marcha: false, actual: null, actual_codigo: null,
  pendientes: 0, total: 0, resultados: [],
}

describe("ColaDeAnalisis", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.cola).mockResolvedValue(PARADA)
  })

  it("ofrece analizar las entregas listas", async () => {
    render(<ColaDeAnalisis listas={5} alAvanzar={vi.fn()} alAbrirFicha={vi.fn()} />)

    expect(
      await screen.findByRole("button", { name: "Analizar las 5 entregas listas" }),
    ).toBeInTheDocument()
  })

  it("sin nada listo ni cola en marcha no enseña nada", async () => {
    const { container } = render(
      <ColaDeAnalisis listas={0} alAvanzar={vi.fn()} alAbrirFicha={vi.fn()} />,
    )
    await waitFor(() => expect(api.cola).toHaveBeenCalled())
    expect(container).toBeEmptyDOMElement()
  })

  it("pregunta por la protección de datos antes de enviar nada", async () => {
    const aviso = Object.assign(new Error("Aviso de protección de datos."), { estado: 428 })
    vi.mocked(api.lanzarCola)
      .mockRejectedValueOnce(aviso)
      .mockResolvedValueOnce({ ...PARADA, en_marcha: true, total: 5, pendientes: 4 })
    render(<ColaDeAnalisis listas={5} alAvanzar={vi.fn()} alAbrirFicha={vi.fn()} />)

    await userEvent.click(await screen.findByRole("button", { name: /Analizar las 5/ }))
    expect(await screen.findByText("Aviso de protección de datos.")).toBeInTheDocument()
    expect(api.lanzarCola).toHaveBeenCalledWith(false)

    await userEvent.click(screen.getByRole("button", { name: /Sí, enviarlas/ }))
    expect(api.lanzarCola).toHaveBeenLastCalledWith(true)
    expect(await screen.findByText(/Analizando 1 de 5/)).toBeInTheDocument()
  })

  it("enseña las que han fallado para poder abrirlas", async () => {
    vi.mocked(api.cola).mockResolvedValue({
      ...PARADA, total: 2,
      resultados: [
        { id: "a", codigo_alumno: "AF023", fase: "E1", correcto: true, mensaje: "" },
        { id: "b", codigo_alumno: "AF024", fase: "E1", correcto: false, mensaje: "El motor no responde." },
      ],
    })
    render(<ColaDeAnalisis listas={1} alAvanzar={vi.fn()} alAbrirFicha={vi.fn()} />)

    expect(await screen.findByText("El motor no responde.")).toBeInTheDocument()
    expect(screen.getByText(/1 analizadas, 1 con fallo/)).toBeInTheDocument()
  })
})
