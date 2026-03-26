import { useEffect, useRef, useState } from 'react'
import { cn } from '#/lib/utils'

const DEFAULT_DURATION_SECONDS = 20
const TICK_MS = 100

export interface TurnCountdownProps {
  /** countdown runs and bar uses primary color */
  active: boolean
  /** freeze the timer without resetting it */
  paused?: boolean
  /** when true, bar is always shown (grey when !active) */
  visible?: boolean
  durationSeconds?: number
  /** ms to wait after reaching 0 before calling onEnd (default 1500) */
  graceMs?: number
  onEnd?: () => void
  className?: string
}

export function TurnCountdown({
  active,
  paused = false,
  visible = true,
  durationSeconds = DEFAULT_DURATION_SECONDS,
  graceMs = 1500,
  onEnd,
  className,
}: TurnCountdownProps) {
  const durationMs = durationSeconds * 1000
  const [remainingMs, setRemainingMs] = useState(durationMs)
  const startedAtRef = useRef<number | null>(null)
  const pausedRemainingRef = useRef<number | null>(null)
  const intervalRef = useRef<number | null>(null)
  const graceRef = useRef<number | null>(null)
  const onEndRef = useRef(onEnd)

  useEffect(() => {
    onEndRef.current = onEnd
  }, [onEnd])

  useEffect(() => {
    const clearTimers = () => {
      if (intervalRef.current !== null) {
        window.clearInterval(intervalRef.current)
        intervalRef.current = null
      }
      if (graceRef.current !== null) {
        window.clearTimeout(graceRef.current)
        graceRef.current = null
      }
    }

    if (!active) {
      clearTimers()
      startedAtRef.current = null
      pausedRemainingRef.current = null
      setRemainingMs(durationMs)
      return
    }

    if (paused) {
      // Snapshot remaining time then stop the interval
      if (startedAtRef.current !== null) {
        pausedRemainingRef.current = Math.max(durationMs - (Date.now() - startedAtRef.current), 0)
        startedAtRef.current = null
      }
      clearTimers()
      return
    }

    // active && !paused — start or resume
    const resumeFrom = pausedRemainingRef.current ?? durationMs
    pausedRemainingRef.current = null
    // Shift startedAt so remaining equals resumeFrom
    startedAtRef.current = Date.now() - (durationMs - resumeFrom)
    setRemainingMs(resumeFrom)

    intervalRef.current = window.setInterval(() => {
      const startedAt = startedAtRef.current
      if (startedAt == null) return

      const nextRemainingMs = Math.max(durationMs - (Date.now() - startedAt), 0)
      setRemainingMs(nextRemainingMs)

      if (nextRemainingMs === 0) {
        clearTimers()
        graceRef.current = window.setTimeout(() => {
          graceRef.current = null
          onEndRef.current?.()
        }, graceMs)
      }
    }, TICK_MS)

    return clearTimers
  }, [active, paused, durationMs, graceMs])

  if (!visible) return null

  const progress = Math.max(remainingMs / durationMs, 0)

  return (
    <div className={cn('relative w-full h-0.5', className)}>
      <div className="absolute inset-0 bg-muted rounded-full" />
      <div
        className={cn(
          'absolute inset-y-0 left-0 rounded-full transition-[width] duration-100',
          active ? 'bg-primary' : 'bg-muted',
        )}
        style={{ width: active ? `${progress * 100}%` : '100%' }}
      />
    </div>
  )
}
