import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useState } from 'react'
import { GameCardPreview } from './GameCardPreview'
import { cn } from '#/lib/utils'
import type { CardRarity, GameCardData } from '#/types/card'
import { RARITY_LABELS } from '#/types/card'

interface Props {
  card: GameCardData | null
  onClose: () => void
  onDissolve?: (instanceId: string) => Promise<void>
  dissolveRewards?: Record<CardRarity, number>
  totalCards?: number
}

const rarityDot: Record<CardRarity, string> = {
  common: 'bg-stone-400',
  rare: 'bg-sky-400',
  epic: 'bg-purple-400',
  legendary: 'bg-amber-400',
}

function statColor(v: number): string {
  if (v <= 1) return 'bg-stone-400'
  if (v <= 3) return 'bg-stone-500'
  if (v <= 5) return 'bg-amber-600'
  if (v <= 7) return 'bg-orange-600'
  return 'bg-rose-600'
}

export function CardInspectOverlay({ card, onClose, onDissolve, dissolveRewards, totalCards }: Props) {
  const rewards = dissolveRewards ?? { common: 20, rare: 35, epic: 60, legendary: 90 }
  const [confirming, setConfirming] = useState(false)
  const [dissolving, setDissolving] = useState(false)

  useEffect(() => {
    if (!card) { setConfirming(false); setDissolving(false) }
  }, [card])

  useEffect(() => {
    if (!card) return
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (confirming) setConfirming(false)
        else onClose()
      }
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [card, onClose, confirming])

  const canDissolve = !!card?.instanceId && !!onDissolve && (totalCards === undefined || totalCards > 5)

  async function handleDissolveClick() {
    if (!confirming) { setConfirming(true); return }
    if (!card?.instanceId || !onDissolve) return
    setDissolving(true)
    try {
      await onDissolve(card.instanceId)
    } finally {
      setDissolving(false)
      setConfirming(false)
    }
  }

  return (
    <AnimatePresence>
      {card && (
        <>
          <motion.div
            className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.15 }}
            onClick={() => { if (confirming) setConfirming(false); else onClose() }}
            style={{ cursor: 'pointer' }}
          />
          <div className="fixed inset-0 z-50 flex items-center justify-center pointer-events-none">
            <motion.div
              className="pointer-events-auto flex flex-col items-center gap-3"
              initial={{ scale: 0.88, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.88, opacity: 0 }}
              transition={{ type: 'spring', duration: 0.32, bounce: 0 }}
            >
              <GameCardPreview card={card} width={200} className="rounded-2xl" />

              {/* Info panel */}
              <div
                className="w-[200px] rounded-2xl px-3 py-2.5"
                style={{ background: '#1a1d23' }}
              >
                <p className="truncate text-sm font-bold text-white leading-tight">{card.name}</p>
                <div className="mt-1 flex items-center gap-2">
                  {card.suit && (
                    <span className="rounded bg-white/10 px-1.5 py-px text-[11px] font-bold uppercase tracking-wider text-white/60">
                      {card.suit}
                    </span>
                  )}
                  <div className={cn('h-2 w-2 rounded-full', rarityDot[card.rarity])} />
                  <span className="text-xs text-white/40">{RARITY_LABELS[card.rarity]}</span>
                </div>
                {card.description?.trim() && (
                  <p className="mt-1.5 text-xs leading-relaxed text-white/50">{card.description.trim()}</p>
                )}
                {/* Stats */}
                <div className="mt-2.5 flex items-center justify-center gap-3">
                  {(['strengthTop', 'strengthRight', 'strengthBottom', 'strengthLeft'] as const).map((key, i) => (
                    <div key={i} className="flex flex-col items-center gap-1">
                      <div className={cn('flex h-7 w-7 items-center justify-center rounded-full', statColor(card[key]))}>
                        <span className="text-sm font-black tabular-nums leading-none text-white">
                          {card[key]}
                        </span>
                      </div>
                      <span className="text-[10px] text-white/30 uppercase">{['С', 'В', 'Ю', 'З'][i]}</span>
                    </div>
                  ))}
                </div>

                {/* Dissolve section */}
                {canDissolve ? (
                  <div className="mt-3 border-t border-white/10 pt-3">
                    <AnimatePresence mode="wait">
                      {confirming ? (
                        <motion.div
                          key="confirm"
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -4 }}
                          transition={{ duration: 0.12 }}
                          className="flex items-center gap-2"
                        >
                          <button
                            className="flex-1 cursor-pointer rounded-lg bg-red-500/20 py-2 text-xs font-bold text-red-400 transition-colors hover:bg-red-500/30 disabled:opacity-50"
                            onClick={handleDissolveClick}
                            disabled={dissolving}
                          >
                            {dissolving ? 'Распыление...' : 'Подтвердить'}
                          </button>
                          <button
                            className="cursor-pointer rounded-lg bg-white/5 px-3 py-2 text-xs text-white/40 transition-colors hover:bg-white/10"
                            onClick={() => setConfirming(false)}
                            disabled={dissolving}
                          >
                            Отмена
                          </button>
                        </motion.div>
                      ) : (
                        <motion.button
                          key="dissolve"
                          initial={{ opacity: 0, y: 4 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -4 }}
                          transition={{ duration: 0.12 }}
                          className="flex w-full cursor-pointer items-center justify-between rounded-lg bg-red-500/20 px-3 py-2 text-left transition-colors hover:bg-red-500/30"
                          onClick={handleDissolveClick}
                        >
                          <span className="text-xs text-red-400">Распылить</span>
                          <span className="flex items-center gap-1 text-xs font-semibold text-amber-400">
                            +{rewards[card.rarity]}
                            <svg className="h-3.5 w-3.5" viewBox="0 0 24 24" fill="currentColor">
                              <circle cx="12" cy="12" r="10" />
                              <text x="12" y="16" textAnchor="middle" fontSize="12" fill="#1a1d23" fontWeight="bold">₽</text>
                            </svg>
                          </span>
                        </motion.button>
                      )}
                    </AnimatePresence>
                  </div>
                ) : card?.instanceId && totalCards !== undefined && totalCards <= 5 ? (
                  <p className="mt-3 border-t border-white/10 pt-3 text-center text-xs text-white/30">
                    Нельзя распылить — в коллекции минимум карт (≤5)
                  </p>
                ) : null}
              </div>
            </motion.div>
          </div>
        </>
      )}
    </AnimatePresence>
  )
}
