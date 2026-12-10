import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { api } from "../lib/api"
import type { EstadoEnFase, FilaDeRegistro, ResultadoAnalisis } from "../lib/tipos"
import { PorRevisar } from "./PorRevisar"

vi.mock("../lib/api")
// pdf.js no corre en jsdom: el visor se sustituye por uno que enseña la cita.
vi.mock("../componentes/revision/VisorPdf", () => ({
  VisorPdf: ({ cita }: { cita?: string }) => <p>visor: {cita ?? "sin cita"}</p>,
}))

function estado(id: string): EstadoEnFase {
  return {
    entrega_id: id, estado: "ANALIZADO", semaforo_propuesto: "AMBAR",
    semaforo_final: null, version: 1, en_cola: false,
  }
}

function fila(codigo: string, nombre: string, id: string): FilaDeRegistro {
  return {
    student_id: codigo, nombre, ccaa: "AND", centro: "AND-MAL-01", ciclo: "AYF",
    fases: { E1: estado(id), E2: null, E3: null, FINAL: null },
  }
}

function resultado(id: string, codigo: string, localizada = true): ResultadoAnalisis {
  return {
    entrega: {
      id, codigo_alumno: codigo, ciclo: "AYF", fase: "E1", version: 1,
      nombre_archivo: "x.pdf", huella: "a".repeat(64), recibida_en: "2026-12-10T10:00:00",
      estado: "ANALIZADO", motivo_bloqueo: null, version_criterios: "v2026-2027", modalidad: null,
    },
    informe: {
      identificacion: {
        alumno: codigo, ciclo: "AYF", modalidad: "No registrada", fase: "E1",
        version: "1", archivo: "x.pdf", criterios: "v2026-2027", fecha: "2026-12-10",
      },
      control_administrativo: [], resumen: "", sintesis_provisional: "Síntesis.",
      valoraciones: [{
        dimension: "D01", nivel: "EN_DESARROLLO", prioridad: "P2",
        evidencia: { cita: `Cita de ${codigo}`, apartado: "1" },
        observacion: `Observación de ${codigo}`, evidencia_localizada: localizada,
      }],
      fortalezas: [], prioridades: [], prioridades_descartadas: [], dudas: [],
      indicios: [], reparos: [], dimensiones_ausentes: [], continuidad: [],
      continuidad_nota: null, semaforo_propuesto: "AMBAR", semaforo_final_docente: null,
      recomendacion: "", nota_propuesta_sistema: null, estado_nota: "pendiente_de_rubrica",
      version_rubrica: null, ponderaciones_nota: null, nota_final_docente: null,
      motivo_modificacion_nota: null, motor: "gpt-ejemplo",
    },
    devolucion: null, motor: "gpt-ejemplo", aviso: null,
  } as unknown as ResultadoAnalisis
}

const REGISTRO = {
  filas: [fila("ALU-260001", "Ana Ejemplo Prueba", "e-1"), fila("ALU-260002", "Bruno Inventado", "e-2")],
  resumen: { analizandose: null, total_cola: 0, por_revisar: 2, incidencias: 0, revisadas: 0, sin_entregar: 0 },
  avance: [],
}

describe("PorRevisar", () => {
  beforeEach(() => {
    vi.resetAllMocks()
    vi.mocked(api.registro).mockResolvedValue(REGISTRO)
    vi.mocked(api.archivos).mockResolvedValue({ carpeta: "C:/CESUR/02_EXPEDIENTES_ALUMNOS/ALU-260001/02_ENTREGA_1", archivos: [] })
    vi.mocked(api.analisis).mockImplementation(async (id: string) =>
      id === "e-1" ? resultado("e-1", "ALU-260001") : resultado("e-2", "ALU-260002"))
  })

  it("confirmar y siguiente cierra la revisión y abre la siguiente", async () => {
    vi.mocked(api.revisar).mockImplementation(async (id: string) => resultado(id, "ALU-260001"))
    render(<PorRevisar />)
    await screen.findByText("Observación de ALU-260001")

    await userEvent.selectOptions(screen.getByLabelText("Semáforo final"), "AMBAR")
    await userEvent.click(screen.getByRole("button", { name: /confirmar y siguiente/i }))

    await waitFor(() => expect(api.revisar).toHaveBeenCalled())
    await screen.findByText("Observación de ALU-260002")
    expect(vi.mocked(api.revisar).mock.calls[0][0]).toBe("e-1")
    expect(vi.mocked(api.revisar).mock.calls[0][1]).toMatchObject({ cerrar: true, semaforo_final_docente: "AMBAR" })
  })

  it("al cerrar dice que está guardado y lo que queda: copiar y marcar devuelta", async () => {
    vi.mocked(api.revisar).mockImplementation(async (id: string) => resultado(id, "ALU-260001"))
    vi.mocked(api.marcarComunicada).mockResolvedValue({} as never)
    render(<PorRevisar />)
    await screen.findByText("Observación de ALU-260001")

    await userEvent.selectOptions(screen.getByLabelText("Semáforo final"), "AMBAR")
    await userEvent.click(screen.getByRole("button", { name: /confirmar y siguiente/i }))

    const aviso = await screen.findByRole("status")
    expect(aviso).toHaveTextContent("(ALU-260001) cerrada")
    expect(aviso).toHaveTextContent("guardados en su carpeta")
    await userEvent.click(within(aviso).getByRole("button", { name: /ya la he devuelto/i }))
    expect(api.marcarComunicada).toHaveBeenCalledWith("e-1")
    expect(await within(aviso).findByText("Marcada como devuelta al alumno.")).toBeInTheDocument()
  })

  it("seleccionar una observación pasa su cita al visor", async () => {
    render(<PorRevisar />)

    await userEvent.click(await screen.findByText(/Cita de ALU-260001/))

    expect(screen.getByText("visor: Cita de ALU-260001")).toBeInTheDocument()
  })

  it("una cita no localizada no bloquea confirmar", async () => {
    vi.mocked(api.analisis).mockResolvedValue(resultado("e-1", "ALU-260001", false))
    render(<PorRevisar />)
    await screen.findByText("Observación de ALU-260001")

    await userEvent.selectOptions(screen.getByLabelText("Semáforo final"), "AMBAR")

    expect(screen.getByRole("button", { name: /confirmar y siguiente/i })).toBeEnabled()
  })

  it("pulsar otra de la lista la abre", async () => {
    render(<PorRevisar />)
    await screen.findByText("Observación de ALU-260001")

    await userEvent.click(screen.getByRole("button", { name: /bruno inventado/i }))

    await waitFor(() => expect(screen.getByText("Observación de ALU-260002")).toBeInTheDocument())
  })

  it("sin pendientes lo dice", async () => {
    vi.mocked(api.registro).mockResolvedValue({ ...REGISTRO, filas: [] })
    render(<PorRevisar />)

    expect(await screen.findByText("No queda nada por revisar")).toBeInTheDocument()
  })
})
