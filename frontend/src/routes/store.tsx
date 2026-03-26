import { useEffect, useState, useCallback, useRef } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { GameCardPreview } from '#/components/GameCardPreview'
import {
  apiCardToGameCard,
  claimDailyPack,
  getDailyPackStatus,
  getShopSets,
  getToken,
  openShopSet,
  patchStoredPlayer,
} from '#/lib/api'
import { icons } from '#/lib/icons'
import { cn } from '#/lib/utils'
import type { DailyPackResponse, DailyPackStatus, SetOpenResponse, ShopSet } from '#/types/api'
import type { CardRarity } from '#/types/card'

export const Route = createFileRoute('/store')({
  component: StorePage,
})

// ─── Rarity Theming ────────────────────────────────────────────────────────────

const RARITY_NAMES: Record<string, string> = {
  common: 'Обыч.',
  rare: 'Ред.',
  epic: 'Эпик.',
  legendary: 'Лег.',
}

interface SetCardTheme {
  topGradient: string
  tierLabel: string
  stars: number
  buyGlow: string
  ray: string
  glowStrong: string
  textColor: string
  bgColor: string
  chestGlow: string
}

const SET_CARD_THEMES: Record<CardRarity, SetCardTheme> = {
  common: {
    topGradient: 'linear-gradient(145deg, #b0b7c3 0%, #737b8a 100%)',
    tierLabel: 'ОБЫЧНЫЙ',
    stars: 1,
    buyGlow: 'rgba(156,163,175,0.45)',
    ray: '#9ca3af',
    glowStrong: 'rgba(156,163,175,0.55)',
    textColor: '#d1d5db',
    bgColor: '#0f0f16',
    chestGlow: 'rgba(156,163,175,0.3)',
  },
  rare: {
    topGradient: 'linear-gradient(145deg, #60a5fa 0%, #1d4ed8 100%)',
    tierLabel: 'РЕДКИЙ',
    stars: 2,
    buyGlow: 'rgba(59,130,246,0.45)',
    ray: '#3b82f6',
    glowStrong: 'rgba(59,130,246,0.6)',
    textColor: '#93c5fd',
    bgColor: '#050d1a',
    chestGlow: 'rgba(59,130,246,0.35)',
  },
  epic: {
    topGradient: 'linear-gradient(145deg, #c084fc 0%, #7c3aed 100%)',
    tierLabel: 'ЭПИЧЕСКИЙ',
    stars: 3,
    buyGlow: 'rgba(168,85,247,0.45)',
    ray: '#a855f7',
    glowStrong: 'rgba(168,85,247,0.65)',
    textColor: '#d8b4fe',
    bgColor: '#0d0516',
    chestGlow: 'rgba(168,85,247,0.4)',
  },
  legendary: {
    topGradient: 'linear-gradient(145deg, #fcd34d 0%, #b45309 100%)',
    tierLabel: 'ЛЕГЕНДАРНЫЙ',
    stars: 4,
    buyGlow: 'rgba(251,191,36,0.5)',
    ray: '#fbbf24',
    glowStrong: 'rgba(251,191,36,0.7)',
    textColor: '#fde68a',
    bgColor: '#120c00',
    chestGlow: 'rgba(251,191,36,0.45)',
  },
}

const ID_TO_TIER: Record<number, CardRarity> = {
  1: 'common',
  2: 'rare',
  3: 'epic',
  4: 'legendary',
}

// ─── Sparkles + Rays (overlay) ────────────────────────────────────────────────

const SPARKLE_CONFIGS = [
  { x: -140, y:  -80, size: 10, delay: 0.02 },
  { x:  120, y: -110, size:  7, delay: 0.10 },
  { x: -100, y:   80, size: 12, delay: 0.16 },
  { x:  145, y:   55, size:  8, delay: 0.13 },
  { x:  -35, y: -155, size:  9, delay: 0.05 },
  { x:   70, y:  145, size:  7, delay: 0.21 },
  { x: -165, y:   15, size:  8, delay: 0.26 },
  { x:   95, y:  -75, size:  6, delay: 0.07 },
  { x:  165, y:  -35, size:  9, delay: 0.19 },
  { x:  -75, y:  155, size:  7, delay: 0.23 },
  { x:   40, y: -165, size:  6, delay: 0.14 },
  { x:  -50, y:  110, size:  8, delay: 0.29 },
]

function makeRayGradient(color: string): string {
  const stops: string[] = []
  for (let i = 0; i < 8; i++) {
    const base = i * 45
    stops.push(`transparent ${base}deg ${base + 2}deg`)
    stops.push(`${color} ${base + 2}deg ${base + 13}deg`)
    stops.push(`transparent ${base + 13}deg ${(i + 1) * 45}deg`)
  }
  return `conic-gradient(${stops.join(', ')})`
}

// ─── Countdown ────────────────────────────────────────────────────────────────

function useCountdown(targetIso: string | null, onExpire?: () => void) {
  const [timeLeft, setTimeLeft] = useState('')
  const onExpireRef = useRef(onExpire)
  onExpireRef.current = onExpire

  useEffect(() => {
    if (!targetIso) return
    const update = () => {
      const diff = new Date(targetIso).getTime() - Date.now()
      if (diff <= 0) {
        setTimeLeft('00:00:00')
        onExpireRef.current?.()
        return
      }
      const h = Math.floor(diff / 3600000)
      const m = Math.floor((diff % 3600000) / 60000)
      const s = Math.floor((diff % 60000) / 1000)
      setTimeLeft(`${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`)
    }
    update()
    const id = setInterval(update, 1000)
    return () => clearInterval(id)
  }, [targetIso])

  return timeLeft
}

// ─── Currency Bar ─────────────────────────────────────────────────────────────

function CurrencyBar({ currency }: { currency: number }) {
  const reduced = useReducedMotion()
  return (
    <div className="flex items-center justify-between gap-3 rounded-[24px] border border-black/6 dark:border-white/8 bg-white dark:bg-card px-5 py-3 shadow-[0_2px_12px_rgba(27,31,35,0.06)] dark:shadow-[0_2px_12px_rgba(0,0,0,0.25)]">
      <span className="text-xs font-semibold uppercase tracking-[0.16em] text-[#7c8188] dark:text-muted-foreground">
        Баланс
      </span>
      <div className="overflow-hidden">
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.span
            key={currency}
            className="block text-lg font-bold tracking-[-0.03em] text-[#1f1f24] dark:text-foreground"
            initial={reduced ? false : { opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reduced ? {} : { opacity: 0, y: 10 }}
            transition={{ duration: 0.18, ease: 'easeOut' }}
          >
            {currency} монет
          </motion.span>
        </AnimatePresence>
      </div>
    </div>
  )
}

// ─── Chest Art ───────────────────────────────────────────────────────────────

function ChestArt({ tier, size = 'md' }: { tier: CardRarity; size?: 'sm' | 'md' }) {
  const theme = SET_CARD_THEMES[tier]
  const dim = size === 'sm' ? 48 : 60

  return (
    <div className="relative flex items-center justify-center" style={{ width: dim, height: dim }}>
      {/* Glow */}
      <div
        className="absolute inset-0 rounded-2xl blur-md"
        style={{ background: theme.chestGlow, transform: 'scale(1.2)' }}
      />
      {/* Chest body */}
      <div
        className="relative flex items-center justify-center rounded-2xl border border-white/30"
        style={{
          width: dim,
          height: dim,
          background: theme.topGradient,
          boxShadow: `0 4px 16px ${theme.chestGlow}`,
        }}
      >
        {/* Lid line */}
        <div
          className="absolute left-0 right-0 border-t border-white/40"
          style={{ top: '40%' }}
        />
        {/* Lock */}
        <div className="relative flex h-6 w-6 items-center justify-center rounded-lg border border-white/40 bg-white/25">
          <img src={icons.fire} alt="" className="h-3 w-3 object-contain" aria-hidden />
        </div>
        {/* Shine */}
        <div className="absolute left-2 top-2 h-2 w-4 rounded-full bg-white/30 blur-sm" />
      </div>
    </div>
  )
}

// ─── Stars ────────────────────────────────────────────────────────────────────

function Stars({ count }: { count: number }) {
  return (
    <div className="flex items-center gap-0.5">
      {Array.from({ length: 4 }, (_, i) => (
        <div
          key={i}
          className={cn(
            'h-1.5 w-1.5 rotate-45 rounded-[1px]',
            i < count ? 'bg-white' : 'bg-white/20',
          )}
        />
      ))}
    </div>
  )
}

// ─── Chest Card (2×2 grid item) ───────────────────────────────────────────────

function ChestCard({
  set,
  tier,
  currency,
  disabled,
  onBuy,
}: {
  set: ShopSet
  tier: CardRarity
  currency: number
  disabled: boolean
  onBuy: () => void
}) {
  const reduced = useReducedMotion()
  const theme = SET_CARD_THEMES[tier]
  const canAfford = currency >= set.price
  const rarities = ['common', 'rare', 'epic', 'legendary'] as const

  return (
    <motion.div
      className="overflow-hidden rounded-[22px] border border-black/8 dark:border-white/8 bg-white dark:bg-card shadow-[0_4px_16px_rgba(27,31,35,0.07)] dark:shadow-[0_4px_16px_rgba(0,0,0,0.25)]"
      whileTap={reduced ? undefined : { scale: 0.97 }}
      transition={{ duration: 0.12 }}
    >
      {/* Gradient top */}
      <div
        className="flex flex-col items-center px-3 pb-3 pt-3 gap-2"
        style={{ background: theme.topGradient }}
      >
        <div className="flex w-full items-center justify-between">
          <Stars count={theme.stars} />
          <span className="rounded-full bg-white/20 px-2 py-0.5 text-[9px] font-black uppercase tracking-[0.15em] text-white">
            {theme.tierLabel}
          </span>
        </div>
        <ChestArt tier={tier} size="md" />
      </div>

      {/* Bottom info */}
      <div className="flex flex-col gap-2 px-3 pb-3 pt-2.5">
        <p className="text-[11px] font-bold leading-none tracking-[-0.01em] text-[#1f1f24] dark:text-foreground truncate">
          {set.name}
        </p>

        {/* Rarity weights mini pills */}
        {set.weights && <div className="flex flex-wrap gap-1">
          {rarities.map((r) => (
            <span
              key={r}
              className="rounded-full px-1.5 py-0.5 text-[9px] font-semibold"
              style={{
                background:
                  r === 'common' ? '#e5e7eb' : r === 'rare' ? '#dbeafe' : r === 'epic' ? '#ede9fe' : '#fef3c7',
                color:
                  r === 'common' ? '#374151' : r === 'rare' ? '#1d4ed8' : r === 'epic' ? '#7c3aed' : '#92400e',
              }}
            >
              {RARITY_NAMES[r]} {set.weights?.[r] ?? 0}%
            </span>
          ))}
        </div>}

        <motion.button
          type="button"
          className={cn(
            'mt-0.5 w-full rounded-xl py-2 text-[11px] font-bold text-white transition-opacity',
            !canAfford || disabled ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer active:opacity-80',
          )}
          style={{
            background: theme.topGradient,
            boxShadow: canAfford ? `0 4px 12px ${theme.buyGlow}` : 'none',
          }}
          disabled={!canAfford || disabled}
          onClick={onBuy}
          whileTap={reduced || !canAfford || disabled ? undefined : { scale: 0.96 }}
        >
          {set.price} монет
        </motion.button>
      </div>
    </motion.div>
  )
}

// ─── Daily Pack Card ──────────────────────────────────────────────────────────

function DailyPackCard({
  status,
  disabled,
  onClaim,
  onExpire,
}: {
  status: DailyPackStatus | null
  disabled: boolean
  onClaim: () => void
  onExpire: () => void
}) {
  const reduced = useReducedMotion()
  const countdown = useCountdown(status?.claimed_today ? status.next_claim_at : null, onExpire)
  const canClaim = status !== null && !status.claimed_today

  return (
    <div className="overflow-hidden rounded-[22px] border border-black/8 dark:border-white/8 bg-white dark:bg-card shadow-[0_4px_16px_rgba(27,31,35,0.07)] dark:shadow-[0_4px_16px_rgba(0,0,0,0.25)]">
      {/* Gradient stripe */}
      <div
        className="flex items-center gap-3 px-4 py-3"
        style={{ background: 'linear-gradient(135deg, #34d399 0%, #059669 100%)' }}
      >
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-white/30 bg-white/20">
          <svg className="h-5 w-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M12 8v13m0-13V6a2 2 0 112 2h-2zm0 0V5.5A2.5 2.5 0 109.5 8H12zm-7 4h14M5 12a2 2 0 110-4h14a2 2 0 110 4H5z" />
          </svg>
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-xs font-black uppercase tracking-[0.15em] text-white/80">Ежедневный</p>
          <p className="text-sm font-bold text-white leading-none mt-0.5">Бесплатный пак</p>
        </div>
        <span className="shrink-0 rounded-full bg-white/20 px-2.5 py-1 text-[10px] font-black text-white">
          БЕСПЛАТНО
        </span>
      </div>

      <div className="flex items-center gap-3 px-4 py-3">
        <p className="flex-1 text-xs text-[#61656c] dark:text-muted-foreground leading-5">
          Базовые шансы редкости. Карты без дублей и промо.
        </p>
        {status === null ? (
          <div className="h-8 w-24 animate-pulse rounded-xl bg-gray-100 dark:bg-muted" />
        ) : canClaim ? (
          <motion.button
            type="button"
            className="shrink-0 cursor-pointer rounded-xl bg-emerald-500 px-4 py-2 text-xs font-bold text-white shadow-[0_4px_12px_rgba(52,211,153,0.4)] active:opacity-80"
            disabled={disabled}
            onClick={onClaim}
            whileTap={reduced ? undefined : { scale: 0.96 }}
          >
            Забрать
          </motion.button>
        ) : (
          <div className="shrink-0 flex flex-col items-end gap-0.5">
            <p className="text-[9px] font-semibold uppercase tracking-[0.12em] text-[#7c8188] dark:text-muted-foreground">следующий через</p>
            <p className="font-mono text-xs font-bold tabular-nums text-[#1f1f24] dark:text-foreground">{countdown}</p>
          </div>
        )}
      </div>
    </div>
  )
}

// ─── Pack Open Overlay ────────────────────────────────────────────────────────

type OverlayState = {
  phase: 'opening' | 'reveal'
  setName: string
  tier: CardRarity
  result: SetOpenResponse | DailyPackResponse | null
}

function isSetOpenResponse(r: SetOpenResponse | DailyPackResponse): r is SetOpenResponse {
  return 'currency_spent' in r
}

function PackIcon({ setName, reduced }: { setName: string; reduced: boolean | null }) {
  return (
    <motion.div
      className="flex flex-col items-center"
      animate={reduced ? {} : { y: [0, -16, 0] }}
      transition={{ duration: 1.0, repeat: Infinity, ease: 'easeInOut' }}
    >
      <div className="relative">
        <motion.div
          className="absolute inset-0 scale-[1.35] rounded-3xl blur-2xl"
          style={{ background: 'rgba(255,221,42,0.45)' }}
          animate={reduced ? {} : { opacity: [0.5, 1, 0.5] }}
          transition={{ duration: 1.2, repeat: Infinity }}
        />
        <div className="relative h-48 w-36 overflow-hidden rounded-2xl bg-linear-to-br from-[#FFDD2A] to-[#f59e0b] shadow-[0_12px_40px_rgba(251,191,36,0.5)]">
          <div className="absolute inset-3 rounded-[18px] border border-white/60 bg-white/18" />
          <div className="absolute left-6 top-7 h-20 w-14 rotate-[-14deg] rounded-2xl border border-black/10 bg-white/45" />
          <div className="absolute right-6 top-8 h-20 w-14 rotate-12 rounded-2xl border border-black/12 bg-white/78" />
          <div className="absolute inset-0 flex items-center justify-center">
            <img src={icons.fire} alt="" className="h-8 w-8 object-contain" aria-hidden />
          </div>
        </div>
      </div>
      <p className="mt-5 text-sm font-bold tracking-wide text-white/70">{setName}</p>
    </motion.div>
  )
}

function PackOpenOverlay({
  phase,
  setName,
  tier,
  result,
  onClose,
}: {
  phase: 'opening' | 'reveal'
  setName: string
  tier: CardRarity
  result: SetOpenResponse | DailyPackResponse | null
  onClose: () => void
}) {
  const reduced = useReducedMotion()
  const card = result?.card
  const revealTier = card ? (card.rarity as CardRarity) : tier
  const theme = SET_CARD_THEMES[revealTier]

  return (
    <motion.div
      className="fixed inset-0 z-50 flex flex-col items-center justify-center overflow-y-auto"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.22 }}
      onClick={phase === 'reveal' ? onClose : undefined}
    >
      <div className="absolute inset-0 bg-[#080810]" />

      <AnimatePresence>
        {phase === 'reveal' && (
          <motion.div
            key="rarity-bg"
            className="absolute inset-0"
            style={{ backgroundColor: theme.bgColor }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.5 }}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {phase === 'opening' && (
          <motion.div
            key="open-glow"
            className="pointer-events-none absolute inset-0"
            style={{ background: 'radial-gradient(ellipse 55% 45% at center, rgba(255,221,42,0.14), transparent 65%)' }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {phase === 'reveal' && (
          <motion.div
            key="reveal-glow"
            className="pointer-events-none absolute inset-0"
            style={{ background: `radial-gradient(ellipse 70% 55% at center, ${theme.glowStrong}, transparent 65%)` }}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {phase === 'reveal' && !reduced && (
          <motion.div
            key="rays"
            className="pointer-events-none absolute inset-0 flex items-center justify-center overflow-hidden"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.4 }}
          >
            <motion.div
              className="h-[200vh] w-[200vh] shrink-0"
              style={{ background: makeRayGradient(theme.ray), opacity: 0.18 }}
              animate={{ rotate: 360 }}
              transition={{ duration: 14, repeat: Infinity, ease: 'linear' }}
            />
          </motion.div>
        )}
      </AnimatePresence>

      {phase === 'reveal' && !reduced && (
        <div className="pointer-events-none absolute inset-0">
          {SPARKLE_CONFIGS.map((s, i) => (
            <motion.div
              key={i}
              className="absolute"
              style={{
                width: s.size, height: s.size,
                background: theme.ray,
                borderRadius: 2,
                left: `calc(50% + ${s.x}px)`,
                top: `calc(50% + ${s.y}px)`,
                marginLeft: -s.size / 2,
                marginTop: -s.size / 2,
                rotate: '45deg',
              }}
              initial={{ scale: 0, opacity: 0 }}
              animate={{ scale: [0, 1.8, 0], opacity: [0, 1, 0] }}
              transition={{ delay: s.delay, duration: 0.65, ease: 'easeOut' }}
            />
          ))}
        </div>
      )}

      <div className="relative z-10 flex w-full max-w-[380px] flex-col items-center px-6 py-14 text-center">
        <AnimatePresence mode="wait">
          {phase === 'opening' ? (
            <motion.div
              key="opening"
              className="flex flex-col items-center gap-8"
              initial={reduced ? false : { opacity: 0, scale: 0.85 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={reduced ? {} : { opacity: 0, scale: 1.15 }}
              transition={{ duration: 0.25 }}
            >
              <PackIcon setName={setName} reduced={reduced} />
              <p className="text-sm font-semibold uppercase tracking-[0.2em] text-white/40">
                Открываем...
              </p>
            </motion.div>
          ) : card ? (
            <motion.div
              key="reveal"
              className="flex w-full flex-col items-center gap-5"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.15 }}
            >
              <motion.p
                className="text-base font-black uppercase tracking-[0.3em]"
                style={{ color: theme.textColor }}
                initial={reduced ? false : { scale: 0, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ type: 'spring', stiffness: 420, damping: 14 }}
              >
                {SET_CARD_THEMES[card.rarity as CardRarity].tierLabel}
              </motion.p>

              <motion.div
                initial={reduced ? false : { scale: 0.4, y: 60, opacity: 0 }}
                animate={{ scale: 1, y: 0, opacity: 1 }}
                transition={{ type: 'spring', stiffness: 260, damping: 22, delay: 0.06 }}
              >
                <GameCardPreview
                  card={apiCardToGameCard(card)}
                  width={200}
                  className="rounded-[22px] border border-white/15 shadow-[0_0_50px_rgba(0,0,0,0.7)]"
                />
              </motion.div>

              <motion.div
                initial={reduced ? false : { y: 18, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ delay: 0.28, duration: 0.3, ease: 'easeOut' }}
              >
                <h2 className="text-2xl font-bold tracking-[-0.02em] text-white">{card.name}</h2>
                {'description' in card && card.description && (
                  <p className="mt-2 max-w-[280px] text-sm leading-6 text-white/50">{card.description}</p>
                )}
                {result && isSetOpenResponse(result) && (
                  <p className="mt-1 text-xs text-white/28">
                    Списано {result.currency_spent} · Баланс: {result.new_balance}
                  </p>
                )}
              </motion.div>

              <motion.p
                className="mt-2 text-xs font-semibold uppercase tracking-[0.18em] text-white/22"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 1.0 }}
              >
                Нажмите, чтобы закрыть
              </motion.p>
            </motion.div>
          ) : null}
        </AnimatePresence>
      </div>
    </motion.div>
  )
}

// ─── Store Page ───────────────────────────────────────────────────────────────

function StorePage() {
  const navigate = useNavigate()
  const [sets, setSets] = useState<ShopSet[]>([])
  const [currency, setCurrency] = useState(0)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [overlay, setOverlay] = useState<OverlayState | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [dailyStatus, setDailyStatus] = useState<DailyPackStatus | null>(null)

  useEffect(() => {
    const token = getToken()
    if (!token) { navigate({ to: '/' }); return }

    let cancelled = false

    Promise.all([getShopSets(), getDailyPackStatus()])
      .then(([shopData, daily]) => {
        if (cancelled) return
        setSets(shopData.sets)
        setCurrency(shopData.currency)
        patchStoredPlayer({ currency: shopData.currency })
        setDailyStatus(daily)
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof Error && err.message === 'Unauthorized') { navigate({ to: '/' }); return }
        setLoadError(err instanceof Error ? err.message : 'Ошибка загрузки магазина')
      })
      .finally(() => { if (!cancelled) setLoading(false) })

    return () => { cancelled = true }
  }, [navigate])

  const sortedSets = [...sets].sort((a, b) => a.id - b.id)

  const handleBuy = useCallback(async (set: ShopSet) => {
    const tier = ID_TO_TIER[set.id] ?? 'common'
    setOverlay({ phase: 'opening', setName: set.name, tier, result: null })
    setActionError(null)
    try {
      const result = await openShopSet(set.id)
      setOverlay((prev) => prev ? { ...prev, phase: 'reveal', result } : null)
      setCurrency(result.new_balance)
      patchStoredPlayer({ currency: result.new_balance })
    } catch (err) {
      setOverlay(null)
      if (err instanceof Error && err.message === 'Unauthorized') { navigate({ to: '/' }); return }
      setActionError(err instanceof Error ? err.message : 'Ошибка покупки')
    }
  }, [navigate])

  const handleClaimDaily = useCallback(async () => {
    setOverlay({ phase: 'opening', setName: 'Бесплатный пак', tier: 'common', result: null })
    setActionError(null)
    try {
      const result = await claimDailyPack()
      setOverlay((prev) => prev ? { ...prev, phase: 'reveal', result } : null)
      setDailyStatus({ claimed_today: true, next_claim_at: result.next_claim_at })
    } catch (err) {
      setOverlay(null)
      if (err instanceof Error && err.message === 'Unauthorized') { navigate({ to: '/' }); return }
      setActionError(err instanceof Error ? err.message : 'Ошибка получения пака')
    }
  }, [navigate])

  if (loading) {
    return (
      <main className="flex min-h-dvh items-center justify-center text-muted-foreground">
        Загрузка...
      </main>
    )
  }

  if (loadError) {
    return (
      <main className="flex min-h-dvh items-center justify-center px-4">
        <p className="text-sm text-destructive">{loadError}</p>
      </main>
    )
  }

  return (
    <>
      <AnimatePresence>
        {overlay && (
          <PackOpenOverlay
            phase={overlay.phase}
            setName={overlay.setName}
            tier={overlay.tier}
            result={overlay.result}
            onClose={() => setOverlay(null)}
          />
        )}
      </AnimatePresence>

      <main className="min-h-dvh px-4 py-5 text-[#1f1f24] dark:text-foreground">
        <div className="mx-auto flex w-full max-w-[420px] flex-col gap-4 pb-8">
          {/* Header */}
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#7c8188] dark:text-muted-foreground">
              Магазин
            </p>
            <h1 className="mt-1 text-2xl font-bold tracking-[-0.03em]">Наборы карт</h1>
          </div>

          <CurrencyBar currency={currency} />

          {/* Daily pack */}
          <DailyPackCard
            status={dailyStatus}
            disabled={overlay !== null}
            onClaim={handleClaimDaily}
            onExpire={() => getDailyPackStatus().then(setDailyStatus).catch(() => {})}
          />

          {/* 2×2 chest grid */}
          <div>
            <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-[#7c8188] dark:text-muted-foreground">
              Наборы
            </p>
            <div className="grid grid-cols-2 gap-3">
              {sortedSets.map((set) => (
                <ChestCard
                  key={set.id}
                  set={set}
                  tier={ID_TO_TIER[set.id] ?? 'common'}
                  currency={currency}
                  disabled={overlay !== null}
                  onBuy={() => handleBuy(set)}
                />
              ))}
            </div>
          </div>

          {actionError && (
            <p className="text-sm font-medium text-destructive">{actionError}</p>
          )}
        </div>
      </main>
    </>
  )
}
