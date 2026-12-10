import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

vi.mock("../../lib/api")

import { api } from "../../lib/api"
import { AvisoDeCierre } from "./AvisoDeCierre"
import { CierreDeLaEntrega } from "./CierreDeLaEntrega"
import { DondeEsta } from "./DondeEsta"

const CARPETA = "C:/CESUR_2026-2027/02_EXPEDIENTES_ALUMNOS/ALU-260023/02_ENTREGA_1"
const ARCHIVOS = {
  carpeta: CARPETA,
  archivos: [
    { clase: "original" as const, nombre: "ALU-260023_E1_v01.pdf", ruta: `${CARPETA}/00_ORIGINAL/ALU-260023_E1_v01.pdf` },
    { clase: "informe_aprobado" as const, nombre: "x.pdf", ruta: `${CARPETA}/02_INFORME_INTERNO/ALU-260023_E1_v01_INFORME_INTERNO_APROBADO.pdf` },
    { clase: "devolucion_aprobada" as const, nombre: "y.pdf", ruta: `${CARPETA}/03_FEEDBACK_DOCENTE/ALU-260023_E1_v01_FEEDBACK_APROBADO.pdf` },
  ],
}
const DEVOLUCION = {
  apertura: "Buen arranque.", fortalezas: ["Sector concreto."],
  acciones: ["Cita el informe sectorial."], cierre: "Adelante.",
}

describe("DondeEsta", () => {
  beforeEach(() => {
    vi.mocked(api.archivos).mockResolvedValue(ARCHIVOS)
    vi.mocked(api.abrirCarpeta).mockResolvedValue(undefined)
  })

  it("enseña la carpeta y cada archivo con su ruta completa, y la abre", async () => {
    render(<DondeEsta id="e-1" />)

    expect(await screen.findByText(CARPETA)).toBeInTheDocument()
    expect(screen.getByText("Informe interno · versión aprobada")).toBeInTheDocument()
    expect(screen.getByText(ARCHIVOS.archivos[2].ruta)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Abrir la carpeta" }))
    expect(api.abrirCarpeta).toHaveBeenCalledWith("e-1")
  })

  it("sin expediente lo dice en vez de enseñar una ruta vacía", async () => {
    vi.mocked(api.archivos).mockResolvedValue({ carpeta: null, archivos: [] })
    render(<DondeEsta id="e-1" />)

    expect(await screen.findByText(/no está archivada en el expediente/)).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Abrir la carpeta" })).not.toBeInTheDocument()
  })
})

describe("CierreDeLaEntrega", () => {
  beforeEach(() => {
    vi.mocked(api.archivos).mockResolvedValue(ARCHIVOS)
    vi.mocked(api.analisis).mockResolvedValue({ devolucion: DEVOLUCION } as never)
  })

  it("aprobada: devolución lista para copiar y la marca de devuelta", async () => {
    const devuelta = { id: "e-1", estado: "COMUNICADO" }
    vi.mocked(api.marcarComunicada).mockResolvedValue(devuelta as never)
    const alDevolver = vi.fn()
    render(<CierreDeLaEntrega id="e-1" estado="APROBADO" alDevolver={alDevolver} />)

    expect(await screen.findByText(/Buen arranque\./)).toBeInTheDocument()
    expect(screen.getByText(/Lo que queda: copia la devolución/)).toBeInTheDocument()
    await userEvent.click(screen.getByRole("button", { name: "Ya la he devuelto al alumno" }))
    expect(alDevolver).toHaveBeenCalledWith(devuelta)
  })

  it("devuelta: ya no ofrece marcarla otra vez", async () => {
    render(<CierreDeLaEntrega id="e-1" estado="COMUNICADO" alDevolver={vi.fn()} />)

    expect(await screen.findByText("Corrección cerrada y devuelta al alumno")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Ya la he devuelto al alumno" })).not.toBeInTheDocument()
  })
})

describe("AvisoDeCierre", () => {
  const CIERRE = { id: "e-1", codigo: "ALU-260023", nombre: "Ana Ejemplo", devolucion: DEVOLUCION }

  it("con expediente dice que está guardado en su carpeta", async () => {
    vi.mocked(api.archivos).mockResolvedValue(ARCHIVOS)
    render(<AvisoDeCierre cierre={CIERRE} alQuitar={vi.fn()} />)

    expect(await screen.findByText(/guardados en su carpeta/)).toBeInTheDocument()
  })

  it("sin expediente no dice que esté en una carpeta", async () => {
    vi.mocked(api.archivos).mockResolvedValue({ carpeta: null, archivos: [] })
    render(<AvisoDeCierre cierre={CIERRE} alQuitar={vi.fn()} />)

    expect(await screen.findByText(/no está archivada en el expediente/)).toBeInTheDocument()
    expect(screen.queryByText(/guardados en su carpeta/)).not.toBeInTheDocument()
  })
})
