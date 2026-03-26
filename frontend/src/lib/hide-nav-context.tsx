import { createContext, useContext } from 'react'

export const HideNavContext = createContext<((hide: boolean) => void) | null>(null)

export function useSetHideNav(): ((hide: boolean) => void) | null {
  return useContext(HideNavContext)
}
