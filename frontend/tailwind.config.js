export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Los nombres de antes, con los valores del estilo «claro vibrante»:
        // las pantallas que no se han rehecho se leen igual que las nuevas.
        papel: "#ffffff",
        tinta: "#1e293b",
        grisclaro: "#e9ebf2",
        gris: "#64748b",
        // Una sola tinta de color, reservada a lo que espera una decisión
        // del docente. No decora nada mas.
        senal: "#b45309",
        // «Claro vibrante» (diseño 2026-12-10): índigo principal y estados
        // con color. Cada tono con su fondo suave y su texto fuerte.
        indigo: { DEFAULT: "#4f46e5", suave: "#eef2ff", fuerte: "#4338ca" },
        exito: { DEFAULT: "#10b981", suave: "#ecfdf5", fuerte: "#047857" },
        aviso: { DEFAULT: "#f59e0b", suave: "#fffbeb", fuerte: "#b45309" },
        peligro: { DEFAULT: "#ef4444", suave: "#fef2f2", fuerte: "#b91c1c" },
        fondo: "#f6f7fb",
        borde: "#e9ebf2",
      },
      boxShadow: {
        tarjeta: "0 1px 2px rgba(15,23,42,.06)",
        boton: "0 6px 16px -6px #4f46e5",
      },
      fontFamily: {
        titulo: ["Plus Jakarta Sans", "Inter", "sans-serif"],
        base: ["Inter", "Helvetica Neue", "Arial", "sans-serif"],
        mono: ["JetBrains Mono", "Consolas", "monospace"],
      },
      maxWidth: {
        lectura: "66ch",
      },
    },
  },
  plugins: [],
}
