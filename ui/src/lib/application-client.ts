import { createContext, useContext } from "react"
import type { DesktopBridge } from "./desktop"

export type ApplicationTransport = {
  getClient: () => DesktopBridge | null
  onReady: (listener: () => void) => () => void
}

export const ApplicationContext = createContext<ApplicationTransport | null>(null)

export function useApplication(): ApplicationTransport {
  const transport = useContext(ApplicationContext)
  if (!transport) throw new Error("HARNS requires an application transport.")
  return transport
}
