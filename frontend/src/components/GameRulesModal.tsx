import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { X } from 'lucide-react'
import { GameCardView } from '#/components/GameCard'
import { Button } from '#/components/ui/button'
import { cn } from '#/lib/utils'
import type { GameCardData } from '#/types/card'

interface GameRulesModalProps {
  isOpen: boolean
  onClose: () => void
}

// ─── Card scaling helper ────────────────────────────────────────────────────

const FULL_CARD_WIDTH = 180
const FULL_CARD_HEIGHT = 240
const PREVIEW_WIDTH = 110

function CardPreview({ card, isOwn }: { card: GameCardData; isOwn?: boolean }) {
  const s = PREVIEW_WIDTH / FULL_CARD_WIDTH
  return (
    <div
      className="relative overflow-hidden shrink-0"
      style={{ width: PREVIEW_WIDTH, height: PREVIEW_WIDTH * (FULL_CARD_HEIGHT / FULL_CARD_WIDTH) }}
    >
      <div
        className="absolute left-0 top-0 origin-top-left"
        style={{ width: FULL_CARD_WIDTH, height: FULL_CARD_HEIGHT, transform: `scale(${s})` }}
      >
        <GameCardView card={card} isOwn={isOwn} />
      </div>
    </div>
  )
}

// ─── Sample cards ───────────────────────────────────────────────────────────

const SAMPLE_CARD: GameCardData = {
  id: 'sample-1', name: 'Депозит',
  strengthTop: 7, strengthRight: 3, strengthBottom: 5, strengthLeft: 2,
  rarity: 'rare', suit: 'deposit', image: '', description: '',
}

const ATTACKER_CARD: GameCardData = {
  id: 'sample-attacker', name: 'Атака',
  strengthTop: 5, strengthRight: 7, strengthBottom: 3, strengthLeft: 4,
  rarity: 'rare', suit: 'deposit', image: '', description: '',
}

const DEFENDER_CARD: GameCardData = {
  id: 'sample-defender', name: 'Защита',
  strengthTop: 5, strengthRight: 6, strengthBottom: 3, strengthLeft: 4,
  rarity: 'common', suit: 'credit', image: '', description: '',
}

const LEFT_CHAIN_CARD: GameCardData = {
  id: 'chain-1', name: 'Карта A',
  strengthTop: 3, strengthRight: 8, strengthBottom: 3, strengthLeft: 2,
  rarity: 'epic', suit: 'invest', image: '', description: '',
}
const MID_CHAIN_CARD: GameCardData = {
  id: 'chain-2', name: 'Карта B',
  strengthTop: 2, strengthRight: 7, strengthBottom: 2, strengthLeft: 3,
  rarity: 'common', suit: 'credit', image: '', description: '',
}
const RIGHT_CHAIN_CARD: GameCardData = {
  id: 'chain-3', name: 'Карта C',
  strengthTop: 2, strengthRight: 3, strengthBottom: 2, strengthLeft: 2,
  rarity: 'common', suit: 'deposit', image: '', description: '',
}

// ─── Slide components ───────────────────────────────────────────────────────

function SlideIntro() {
  return (
    <div className="flex flex-col gap-5 items-center">
      <p className="text-sm text-muted-foreground text-center leading-relaxed">
        Игроки по очереди ставят карты на поле 3×3. У каждого 5 карт в руке.
        Цель — захватить как можно больше клеток.
      </p>
      <div className="grid grid-cols-3 gap-2">
        {Array.from({ length: 9 }).map((_, i) => (
          <div
            key={i}
            className="w-16 h-16 rounded-xl border border-white/10 bg-white/5 flex items-center justify-center"
          >
            <span className="text-[10px] text-muted-foreground/40">{i + 1}</span>
          </div>
        ))}
      </div>
      <p className="text-xs text-muted-foreground/50 text-center">Сетка 3×3 — 9 клеток, 9 ходов</p>
    </div>
  )
}

function SlideCard() {
  return (
    <div className="flex flex-col gap-5 items-center">
      <p className="text-sm text-muted-foreground text-center leading-relaxed">
        У каждой карты 4 значения по сторонам: верх, право, низ, лево.
      </p>
      <div className="relative flex items-center justify-center my-4">
        <CardPreview card={SAMPLE_CARD} isOwn={true} />
        {/* Top */}
        <div className="absolute -top-6 left-1/2 -translate-x-1/2 flex flex-col items-center">
          <span className="text-[11px] font-bold text-amber-400">7 — верх</span>
          <div className="w-px h-3 bg-amber-400/50" />
        </div>
        {/* Right */}
        <div className="absolute top-1/2 -translate-y-1/2 -right-20 flex items-center gap-1">
          <div className="h-px w-5 bg-sky-400/50" />
          <span className="text-[11px] font-bold text-sky-400">право — 3</span>
        </div>
        {/* Bottom */}
        <div className="absolute -bottom-6 left-1/2 -translate-x-1/2 flex flex-col items-center">
          <div className="w-px h-3 bg-orange-400/50" />
          <span className="text-[11px] font-bold text-orange-400">5 — низ</span>
        </div>
        {/* Left */}
        <div className="absolute top-1/2 -translate-y-1/2 -left-20 flex items-center gap-1">
          <span className="text-[11px] font-bold text-rose-400">лево — 2</span>
          <div className="h-px w-5 bg-rose-400/50" />
        </div>
      </div>
    </div>
  )
}

function SlideCapture() {
  const [captured, setCaptured] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setCaptured(true), 800)
    return () => clearTimeout(t)
  }, [])

  return (
    <div className="flex flex-col gap-4 items-center">
      <p className="text-sm text-muted-foreground text-center leading-relaxed">
        Если ваша сторона карты больше соответствующей стороны соседней — вы её захватываете!
      </p>
      <div className="flex items-center gap-3">
        <div className="flex flex-col items-center gap-1.5">
          <CardPreview card={ATTACKER_CARD} isOwn={true} />
          <span className="text-[10px] text-muted-foreground">Ваша</span>
        </div>
        <div className="flex flex-col items-center gap-1 px-1">
          <span className="text-xl font-black text-amber-400">7</span>
          <span className="text-sm text-muted-foreground">{'>'}</span>
          <span className="text-xl font-black text-rose-400">4</span>
          <span className="mt-1 text-[10px] font-semibold text-amber-400 text-center leading-tight">захват!</span>
        </div>
        <div className="flex flex-col items-center gap-1.5">
          <CardPreview card={DEFENDER_CARD} isOwn={captured ? true : false} />
          <span className="text-[10px] text-muted-foreground">Соперника</span>
        </div>
      </div>
      <p className="text-xs text-muted-foreground/50 text-center">
        Правая сторона вашей карты сравнивается с левой стороной соседней
      </p>
    </div>
  )
}

function SlideChains() {
  return (
    <div className="flex flex-col gap-4 items-center">
      <p className="text-sm text-muted-foreground text-center leading-relaxed">
        Захваченная карта сразу проверяет своих соседей — цепочка!
      </p>
      <div className="flex items-center gap-1.5">
        <div className="flex flex-col items-center gap-1.5">
          <CardPreview card={LEFT_CHAIN_CARD} isOwn={true} />
          <span className="text-[9px] text-amber-400 font-semibold">Ваша</span>
        </div>
        <span className="text-sm text-muted-foreground pb-4">→</span>
        <div className="flex flex-col items-center gap-1.5">
          <CardPreview card={MID_CHAIN_CARD} isOwn={true} />
          <span className="text-[9px] text-amber-400 font-semibold">Захвачена</span>
        </div>
        <span className="text-sm text-muted-foreground pb-4">→</span>
        <div className="flex flex-col items-center gap-1.5">
          <CardPreview card={RIGHT_CHAIN_CARD} isOwn={true} />
          <span className="text-[9px] text-amber-400 font-semibold">Тоже!</span>
        </div>
      </div>
      <p className="text-xs text-muted-foreground/50 text-center">
        Цепочка продолжается пока есть уязвимые соседи
      </p>
    </div>
  )
}

function SlideVictory() {
  return (
    <div className="flex flex-col gap-5 items-center">
      <p className="text-sm text-muted-foreground text-center leading-relaxed">
        По окончании 9 ходов побеждает тот, кто владеет большим числом клеток на поле.
      </p>
      <div className="flex items-center gap-6 rounded-2xl border border-white/10 bg-white/5 px-10 py-5">
        <div className="flex flex-col items-center gap-1">
          <span className="text-3xl font-black text-amber-400">5</span>
          <span className="text-[11px] text-muted-foreground">Вы</span>
        </div>
        <span className="text-3xl font-black text-muted-foreground">:</span>
        <div className="flex flex-col items-center gap-1">
          <span className="text-3xl font-black text-rose-400">4</span>
          <span className="text-[11px] text-muted-foreground">Соперник</span>
        </div>
      </div>
      <p className="text-xs text-muted-foreground/50 text-center">
        Больше клеток = победа. Одинаково = ничья.
      </p>
    </div>
  )
}

// ─── Slide registry ─────────────────────────────────────────────────────────

const SLIDES = [
  { title: 'Как играть',  Component: SlideIntro   },
  { title: 'Карта',       Component: SlideCard    },
  { title: 'Захват',      Component: SlideCapture },
  { title: 'Цепочки',     Component: SlideChains  },
  { title: 'Победа',      Component: SlideVictory },
]

const TOTAL_STEPS = SLIDES.length

// ─── Modal ──────────────────────────────────────────────────────────────────

export function GameRulesModal({ isOpen, onClose }: GameRulesModalProps) {
  const [step, setStep] = useState(0)
  const [direction, setDirection] = useState(1)

  const goTo = (next: number) => {
    setDirection(next > step ? 1 : -1)
    setStep(next)
  }

  const handleNext = () => {
    if (step < TOTAL_STEPS - 1) goTo(step + 1)
    else onClose()
  }

  const handlePrev = () => {
    if (step > 0) goTo(step - 1)
  }

  useEffect(() => {
    if (isOpen) setStep(0)
  }, [isOpen])

  const { title, Component } = SLIDES[step]

  return (
    <AnimatePresence>
      {isOpen && (
        <motion.div
          className="fixed inset-0 z-[70] flex items-center justify-center px-4"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
        >
          {/* Backdrop */}
          <div
            className="absolute inset-0 bg-background/80 backdrop-blur-sm"
            onClick={onClose}
          />

          {/* Modal card */}
          <motion.div
            className="relative z-10 w-full max-w-md rounded-[28px] border border-white/10 bg-background/95 shadow-2xl p-8 overflow-hidden"
            initial={{ opacity: 0, y: 18, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.98 }}
            transition={{ duration: 0.22, ease: [0.215, 0.61, 0.355, 1] }}
          >
            {/* Header */}
            <div className="flex items-center justify-between mb-6">
              <h2 className="text-lg font-bold text-foreground">{title}</h2>
              <button
                onClick={onClose}
                className="rounded-full p-1.5 text-muted-foreground hover:text-foreground hover:bg-white/10 transition-colors"
                aria-label="Закрыть"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Slide body */}
            <div className="min-h-[260px] flex items-center justify-center overflow-hidden">
              <motion.div
                key={step}
                initial={{ x: direction * 48, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                transition={{ duration: 0.2, ease: [0.215, 0.61, 0.355, 1] }}
                className="w-full"
              >
                <Component />
              </motion.div>
            </div>

            {/* Footer */}
            <div className="flex items-center justify-between mt-6">
              {/* Step dots */}
              <div className="flex items-center gap-2">
                {Array.from({ length: TOTAL_STEPS }).map((_, i) => (
                  <button
                    key={i}
                    onClick={() => goTo(i)}
                    className={cn(
                      'rounded-full transition-all duration-200',
                      i === step
                        ? 'w-5 h-2.5 bg-primary'
                        : 'w-2.5 h-2.5 bg-muted-foreground/25 hover:bg-muted-foreground/50',
                    )}
                    aria-label={`Шаг ${i + 1}`}
                  />
                ))}
              </div>

              {/* Nav buttons */}
              <div className="flex items-center gap-2">
                {step > 0 && (
                  <Button variant="ghost" size="sm" className="rounded-xl" onClick={handlePrev}>
                    Назад
                  </Button>
                )}
                <Button size="sm" className="rounded-xl" onClick={handleNext}>
                  {step === TOTAL_STEPS - 1 ? 'Понятно!' : 'Далее'}
                </Button>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
