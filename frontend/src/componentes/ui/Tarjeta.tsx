import type { HTMLAttributes } from "react"

export function Tarjeta({ className = "", ...resto }: HTMLAttributes<HTMLDivElement>) {
  return <div className={`rounded-2xl bg-white shadow-tarjeta ${className}`} {...resto} />
}
