import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

vi.mock("pdfjs-dist", () => {
  const pagina = (texto: string) => ({
    getViewport: () => ({ width: 600, height: 800, convertToViewportRectangle: (r: number[]) => r }),
    getTextContent: async () => ({
      items: [{ str: texto, transform: [1, 0, 0, 1, 10, 10], width: 100, height: 10 }],
    }),
    render: () => ({ promise: Promise.resolve() }),
  })
  return {
    GlobalWorkerOptions: {},
    getDocument: () => ({
      promise: Promise.resolve({
        numPages: 2,
        getPage: async (n: number) => pagina(n === 1 ? "Portada del trabajo" : "El objetivo del proyecto"),
        destroy: () => {},
      }),
    }),
  }
})

import { VisorPdf } from "./VisorPdf"

describe("VisorPdf", () => {
  it("salta a la página de la cita", async () => {
    render(<VisorPdf url="/doc.pdf" cita="objetivo del proyecto" />)

    expect(await screen.findByText("Página 2 de 2")).toBeInTheDocument()
  })

  it("sin encontrar avisa y no rompe", async () => {
    render(<VisorPdf url="/doc.pdf" cita="una frase que no está" />)

    expect(await screen.findByText("No se ha localizado esta cita en el visor")).toBeInTheDocument()
    expect(screen.getByText("Página 1 de 2")).toBeInTheDocument()
  })
})
