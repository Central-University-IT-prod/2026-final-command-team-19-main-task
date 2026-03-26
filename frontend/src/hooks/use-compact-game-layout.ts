import { useEffect, useState, type RefObject } from 'react'
import { getGameCompactLayout } from '#/lib/game-layout'

interface UseCompactGameLayoutOptions {
  initialWidth?: number
  initialHeight?: number
  inset?: number
}

export function useCompactGameLayout<T extends HTMLElement>(
  ref: RefObject<T | null>,
  options?: UseCompactGameLayoutOptions,
) {
  const initialWidth = options?.initialWidth ?? 428
  const initialHeight = options?.initialHeight ?? 700
  const inset = options?.inset ?? 8
  const [compactLayout, setCompactLayout] = useState(() =>
    getGameCompactLayout(initialWidth - inset, initialHeight),
  )

  useEffect(() => {
    const element = ref.current
    if (!element) return

    const updateLayout = (width: number, height: number) => {
      setCompactLayout(getGameCompactLayout(width - inset, height))
    }

    updateLayout(element.clientWidth, element.clientHeight)

    if (typeof ResizeObserver === 'undefined') return

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      const nextWidth = entry?.contentRect.width ?? element.clientWidth
      const nextHeight = entry?.contentRect.height ?? element.clientHeight
      updateLayout(nextWidth, nextHeight)
    })

    observer.observe(element)
    return () => observer.disconnect()
  }, [ref, inset])

  return compactLayout
}
