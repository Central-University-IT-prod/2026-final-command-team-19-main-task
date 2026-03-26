import { motion } from 'motion/react'
import { Button } from '#/components/ui/button'
import type { OnboardingStep } from '#/lib/onboarding'

interface Props {
  step: OnboardingStep
  stepIndex: number
  totalSteps: number
  onNext: () => void
  onSkip: () => void
  onSkipAll: () => void
  isGame: boolean
  isLastMainStep?: boolean
}

export function OnboardingTooltip({ step, stepIndex, totalSteps, onNext, onSkip, onSkipAll, isGame, isLastMainStep }: Props) {
  return (
    <motion.div
      key={step.id}
      initial={{ y: 120, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      exit={{ y: 120, opacity: 0 }}
      transition={{ type: 'spring', stiffness: 400, damping: 30 }}
      style={{
        position: 'fixed',
        bottom: isGame ? '1rem' : '4rem',
        left: 0,
        right: 0,
        zIndex: 55,
      }}
    >
      <div className="max-w-[420px] mx-auto px-4">
        <div className="relative">
          <div className="absolute inset-0 rounded-2xl ring-2 ring-primary/60 animate-pulse pointer-events-none" />
          <div className="relative rounded-2xl border border-black/8 bg-white shadow-[0_8px_30px_rgba(27,31,35,0.12)] px-4 py-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-semibold text-muted-foreground tabular-nums">
                {stepIndex + 1} / {totalSteps}
              </span>
            </div>
            <p className="text-sm font-bold text-[#1f1f24]">{step.title}</p>
            <p className="mt-1 text-sm text-[#61656c] leading-5">{step.body}</p>
            <div className="mt-3 flex gap-2 justify-end">
              {!isLastMainStep && (
                <Button
                  type="button"
                  variant="ghost"
                  className="h-8 rounded-xl px-3 text-xs"
                  onClick={onSkip}
                >
                  Пропустить
                </Button>
              )}
              {isLastMainStep && (
                <Button
                  type="button"
                  variant="ghost"
                  className="h-8 rounded-xl px-3 text-xs"
                  onClick={onSkipAll}
                >
                  Пропустить
                </Button>
              )}
              <Button
                type="button"
                className="h-8 rounded-xl px-3 text-xs font-bold"
                onClick={onNext}
              >
                {stepIndex + 1 < totalSteps ? 'Далее →' : isLastMainStep ? 'Начать тренировку 🤖' : 'Готово'}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </motion.div>
  )
}
