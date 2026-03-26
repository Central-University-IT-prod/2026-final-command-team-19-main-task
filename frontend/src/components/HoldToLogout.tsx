import { useRef, useState } from 'react'
import { motion } from 'motion/react'

const HOLD_DURATION = 1500

export function HoldToLogout({ onConfirm }: { onConfirm: () => void }) {
  const [holding, setHolding] = useState(false)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const start = (e: React.PointerEvent<HTMLDivElement>) => {
    e.currentTarget.setPointerCapture(e.pointerId)
    setHolding(true)
    timerRef.current = setTimeout(() => {
      setHolding(false)
      onConfirm()
    }, HOLD_DURATION)
  }

  const cancel = () => {
    setHolding(false)
    if (timerRef.current) {
      clearTimeout(timerRef.current)
      timerRef.current = null
    }
  }

  return (
    <div
      role="button"
      tabIndex={0}
      onPointerDown={start}
      onPointerUp={cancel}
      onPointerCancel={cancel}
      className="relative overflow-hidden rounded-2xl bg-white dark:bg-card shadow-sm dark:shadow-none cursor-pointer select-none touch-none [-webkit-tap-highlight-color:transparent] outline-none"
    >
      <motion.div
        className="absolute inset-0 bg-red-100"
        initial={{ scaleX: 0 }}
        animate={{ scaleX: holding ? 1 : 0 }}
        transition={{ duration: holding ? HOLD_DURATION / 1000 : 0.15, ease: 'linear' }}
        style={{ originX: 0, pointerEvents: 'none' }}
      />
      <p className="relative p-4 text-center text-sm font-semibold text-red-500" style={{ pointerEvents: 'none' }}>
        {holding ? 'Отпустите для отмены...' : 'Удерживайте для выхода'}
      </p>
    </div>
  )
}
