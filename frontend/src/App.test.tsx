import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import App from "./App"
import { api } from "./lib/api"

vi.mock("./lib/api")
vi.mock("./componentes/revision/VisorPdf", () => ({
  VisorPdf: () => <p>visor</p>,
}))

const ENTORNO = {
  hay_carpeta: true, carpeta: "C:/01_ALUMNOS", persistencia_duradera: true,
  version_criterios: "v2026-2027", motor: "simulado", avisos: [],
}

const ANALIZADA = {
  entrega_id: "e-1", estado: "ANALIZADO", semaforo_propuesto: "AMBAR",
  semaforo_final: null, version: 1, en_cola: false,
}
const RECIBIDA = { ...ANALIZADA, entrega_id: "e-2", estado: "RECIBIDO", semaforo_propuesto: null }

const REGISTRO = {
  filas: [
    {
      student_id: "ALU-260001", nombre: "Ana Ejemplo Prueba", ccaa: "AND", centro: "AND-MAL-01",
      ciclo: "AYF", fases: { E1: ANALIZADA, E2: null, E3: null, FINAL: null },
    },
    {
      student_id: "ALU-260002", nombre: "Bruno Inventado", ccaa: "AND", centro: "AND-MAL-01",
      ciclo: "AYF", fases: { E1: RECIBIDA, E2: null, E3: null, FINAL: null },
    },
  ],
  resumen: { analizandose: null, total_cola: 0, por_revisar: 38, incidencias: 4, revisadas: 0, sin_entregar: 0 },
  avance: [],
}

describe("App", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.entorno).mockResolvedValue(ENTORNO)
    vi.mocked(api.entregas).mockResolvedValue([])
    vi.mocked(api.registro).mockResolvedValue(REGISTRO)
    vi.mocked(api.analisis).mockRejectedValue(new Error("sin análisis en esta prueba"))
  })

  it("arranca en Registro y pinta los contadores", async () => {
    render(<App />)

    const barra = within(screen.getByRole("navigation"))
    expect(barra.getByRole("button", { name: /registro/i })).toHaveAttribute("aria-current", "page")
    await waitFor(() =>
      expect(barra.getByRole("button", { name: /por revisar/i })).toHaveTextContent("38"),
    )
    expect(barra.getByRole("button", { name: /incidencias/i })).toHaveTextContent("4")
  })

  it("una celda analizada del registro abre Por revisar con esa entrega", async () => {
    render(<App />)

    await userEvent.click(await screen.findByRole("button", { name: /ámbar · revisar/i }))

    expect(within(screen.getByRole("navigation")).getByRole("button", { name: /por revisar/i }))
      .toHaveAttribute("aria-current", "page")
    await waitFor(() => expect(api.analisis).toHaveBeenCalledWith("e-1"))
  })

  it("una celda sin analizar abre la ficha", async () => {
    vi.mocked(api.ficha).mockResolvedValue({
      entrega: {
        id: "e-2", codigo_alumno: "ALU-260002", ciclo: "AYF", fase: "E1", version: 1,
        nombre_archivo: "x.pdf", huella: "a".repeat(64), recibida_en: "2026-12-10T10:00:00",
        estado: "RECIBIDO", motivo_bloqueo: null, version_criterios: "v2026-2027", modalidad: null,
      },
      medidas: null, comprobaciones: [], evolucion: null, comparada_con: null, aviso: "",
    })
    render(<App />)

    await userEvent.click(await screen.findByRole("button", { name: /recibida/i }))

    await waitFor(() => expect(api.ficha).toHaveBeenCalledWith("e-2"))
  })

  it("el menú plegado se recuerda al volver a abrir", async () => {
    localStorage.removeItem("revisor.menu-plegado")
    const { unmount } = render(<App />)
    await userEvent.click(await screen.findByRole("button", { name: "Ocultar el menú" }))
    expect(localStorage.getItem("revisor.menu-plegado")).toBe("si")
    unmount()

    render(<App />)
    expect(await screen.findByRole("button", { name: "Mostrar el menú" })).toBeInTheDocument()
    localStorage.removeItem("revisor.menu-plegado")
  })
})
