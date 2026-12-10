import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { BarraLateral } from "./BarraLateral"

const COLA = {
  en_marcha: true, actual: "x", actual_codigo: "ALU-260023",
  pendientes: 9, total: 12, resultados: [
    { id: "a", codigo_alumno: "ALU-1", fase: "E1", correcto: true, mensaje: "" },
    { id: "b", codigo_alumno: "ALU-2", fase: "E1", correcto: true, mensaje: "" },
  ],
}

describe("BarraLateral", () => {
  it("tiene las ocho entradas", () => {
    render(<BarraLateral vista="registro" onCambiar={() => {}} contadores={{ revisar: 0, incidencias: 0 }} cola={null} />)

    expect(screen.getAllByRole("button")).toHaveLength(8)
    expect(screen.getByRole("button", { name: /registro/i })).toHaveAttribute("aria-current", "page")
  })

  it("pinta los contadores de por revisar e incidencias", () => {
    render(<BarraLateral vista="registro" onCambiar={() => {}} contadores={{ revisar: 38, incidencias: 4 }} cola={null} />)

    expect(screen.getByRole("button", { name: /por revisar/i })).toHaveTextContent("38")
    expect(screen.getByRole("button", { name: /incidencias/i })).toHaveTextContent("4")
  })

  it("enseña el avance de la cola", () => {
    render(<BarraLateral vista="registro" onCambiar={() => {}} contadores={{ revisar: 0, incidencias: 0 }} cola={COLA} />)

    expect(screen.getByText("Analizando 3 de 12")).toBeInTheDocument()
  })

  it("avisa al cambiar de vista", async () => {
    const onCambiar = vi.fn()
    render(<BarraLateral vista="registro" onCambiar={onCambiar} contadores={{ revisar: 0, incidencias: 0 }} cola={null} />)

    await userEvent.click(screen.getByRole("button", { name: /criterios/i }))

    expect(onCambiar).toHaveBeenCalledWith("criterios")
  })
})
