import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "../lib/api"
import type { FilaDeRegistro, Registro as RegistroT } from "../lib/tipos"
import { Registro } from "./Registro"

vi.mock("../lib/api")

const VACIAS = { E1: null, E2: null, E3: null, FINAL: null }

function fila(student_id: string, nombre: string, e1: FilaDeRegistro["fases"]["E1"] = null): FilaDeRegistro {
  return {
    student_id, nombre, ccaa: "AND", centro: "AND-MAL-01", ciclo: "AYF",
    fases: { ...VACIAS, E1: e1 },
  }
}

const ANALIZADA = {
  entrega_id: "e-1", estado: "ANALIZADO", semaforo_propuesto: "AMBAR",
  semaforo_final: null, version: 1, en_cola: false,
}

const DATOS: RegistroT = {
  filas: [
    fila("ALU-260001", "Ángela Ejemplo Prueba", ANALIZADA),
    fila("ALU-260002", "Bruno Inventado Ficticio"),
  ],
  resumen: { analizandose: null, total_cola: 0, por_revisar: 1, incidencias: 0, revisadas: 0, sin_entregar: 1 },
  avance: [{ ccaa: "AND", hechas: 1, total: 2 }],
}

describe("Registro", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.registro).mockResolvedValue(DATOS)
    vi.mocked(api.vigilante).mockResolvedValue({
      activo: true, automatico: true, ultima_pasada: null, error: null,
      carpeta_vigilada: "C:/CESUR_2026-2027/01_ENTRADA_TRABAJOS",
    })
  })

  it("busca por nombre sin tildes ni mayúsculas", async () => {
    render(<Registro alAbrir={() => {}} />)
    await screen.findByText("Ángela Ejemplo Prueba")

    await userEvent.type(screen.getByRole("searchbox"), "angela")

    expect(screen.getByText("Ángela Ejemplo Prueba")).toBeInTheDocument()
    expect(screen.queryByText("Bruno Inventado Ficticio")).not.toBeInTheDocument()
  })

  it("la tarjeta Por revisar filtra", async () => {
    render(<Registro alAbrir={() => {}} />)
    await screen.findByText("Bruno Inventado Ficticio")

    await userEvent.click(screen.getByRole("button", { name: /por revisar/i }))

    expect(screen.queryByText("Bruno Inventado Ficticio")).not.toBeInTheDocument()
    expect(screen.getByText("Ángela Ejemplo Prueba")).toBeInTheDocument()
  })

  it("sin entregas enseña «Sin entregar»", async () => {
    render(<Registro alAbrir={() => {}} />)

    const filaBruno = (await screen.findByText("Bruno Inventado Ficticio")).closest("tr")!
    expect(within(filaBruno).getByText("Sin entregar")).toBeInTheDocument()
  })

  it("pulsar una celda analizada abre la revisión", async () => {
    const alAbrir = vi.fn()
    render(<Registro alAbrir={alAbrir} />)

    await userEvent.click(await screen.findByRole("button", { name: /ámbar/i }))

    expect(alAbrir).toHaveBeenCalledWith("e-1", true)
  })

  it("dice el siguiente paso y lleva a él", async () => {
    const alIr = vi.fn()
    render(<Registro alAbrir={() => {}} alIr={alIr} />)

    const paso = await screen.findByRole("note", { name: "Siguiente paso" })
    expect(paso).toHaveTextContent("1 trabajo analizado espera tu revisión")
    await userEvent.click(within(paso).getByRole("button", { name: "Ir a Por revisar" }))
    expect(alIr).toHaveBeenCalledWith("revisar")
  })

  it("con incidencias y nada por revisar, el paso es Incidencias", async () => {
    vi.mocked(api.registro).mockResolvedValue({
      ...DATOS, filas: [fila("ALU-260002", "Bruno Inventado Ficticio")],
      resumen: { ...DATOS.resumen, por_revisar: 0, incidencias: 2 },
    })
    render(<Registro alAbrir={() => {}} alIr={() => {}} />)

    expect(await screen.findByRole("note", { name: "Siguiente paso" }))
      .toHaveTextContent("2 archivos necesitan que digas de quién son")
  })

  it("una entrega cerrada abre su ficha y se lee como devuelta si lo está", async () => {
    const alAbrir = vi.fn()
    vi.mocked(api.registro).mockResolvedValue({
      ...DATOS,
      filas: [fila("ALU-260001", "Ángela Ejemplo Prueba", { ...ANALIZADA, estado: "COMUNICADO", semaforo_final: "AMBAR" })],
    })
    render(<Registro alAbrir={alAbrir} />)

    await userEvent.click(await screen.findByRole("button", { name: /Ámbar · devuelta/ }))
    expect(alAbrir).toHaveBeenCalledWith("e-1", false)
  })

  it("si no se están recogiendo los trabajos lo dice, con el motivo y la carpeta", async () => {
    vi.mocked(api.vigilante).mockResolvedValue({
      activo: true, automatico: true, ultima_pasada: null,
      error: "RuntimeError: no se puede conectar con la base de datos",
      carpeta_vigilada: "C:/CESUR_2026-2027/01_ENTRADA_TRABAJOS",
    })
    render(<Registro alAbrir={() => {}} />)

    const alerta = await screen.findByRole("alert")
    expect(alerta).toHaveTextContent("no está recogiendo los trabajos")
    expect(alerta).toHaveTextContent("no se puede conectar con la base de datos")
    expect(alerta).toHaveTextContent("C:/CESUR_2026-2027/01_ENTRADA_TRABAJOS")
  })

  it("funcionando, no alarma", async () => {
    render(<Registro alAbrir={() => {}} />)

    await screen.findByRole("note", { name: "Siguiente paso" })
    expect(screen.queryByRole("alert")).not.toBeInTheDocument()
  })

  it("enseña el avance por comunidad", async () => {
    render(<Registro alAbrir={() => {}} />)

    const avance = await screen.findByRole("complementary")
    expect(await within(avance).findByText("Andalucía")).toBeInTheDocument()
    expect(within(avance).getByText("50%")).toBeInTheDocument()
  })
})
