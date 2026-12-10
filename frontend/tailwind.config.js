export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        papel: "#FAFAF8",
        tinta: "#111111",
        grisclaro: "#E5E4E0",
        gris: "#6B6B66",
        // Una sola tinta de color, reservada a señalar la relación entre
        // una seccion y lo que deriva de ella. No decora nada mas.
        senal: "#C1301B",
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
