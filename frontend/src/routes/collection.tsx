import { useEffect, useState, useCallback, useRef, useMemo } from 'react'
import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { PointerActivationConstraints } from '@dnd-kit/dom'
import { DragDropProvider, DragOverlay, PointerSensor, useDraggable, useDroppable } from '@dnd-kit/react'
import { AnimatePresence, motion } from 'motion/react'
import type { ComponentProps } from 'react'
import { GameCardPreview } from '#/components/GameCardPreview'
import { CardInspectOverlay } from '#/components/CardInspectOverlay'
import {
  getToken,
  getMyCollection,
  getActiveDeck,
  updateDeck,
  dissolveCard,
  apiCardToGameCard,
  getDissolveConfig,
} from '#/lib/api'
import type { Deck } from '#/types/api'
import type { GameCardData } from '#/types/card'
import { RARITY_LABELS } from '#/types/card'
import { cn } from '#/lib/utils'

export const Route = createFileRoute('/collection')({
  component: CollectionPage,
})

const DECK_SIZE = 5
const COLLECTION_CARD_W = 90
const AUTOSAVE_DEBOUNCE_MS = 600

type DragStartPayload = Parameters<
  NonNullable<ComponentProps<typeof DragDropProvider>['onDragStart']>
>[0]
type DragEndPayload = Parameters<
  NonNullable<ComponentProps<typeof DragDropProvider>['onDragEnd']>
>[0]

const COLLECTION_POINTER_SENSORS = [
  PointerSensor.configure({
    activationConstraints: () => [
      new PointerActivationConstraints.Distance({ value: 8 }),
    ],
  }),
]

function isTouchOnlyDevice(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches
}

// ── Responsive width measurement ────────────────────────────────────────────

function useElementWidth(ref: React.RefObject<HTMLDivElement | null>) {
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    setWidth(el.clientWidth)
    const ro = new ResizeObserver(() => setWidth(el.clientWidth))
    ro.observe(el)
    return () => ro.disconnect()
  }, [ref])
  return width
}

// ── Droppable deck slot ─────────────────────────────────────────────────────

function DroppableDeckSlot({
  index,
  card,
  slotWidth,
  onRemove,
}: {
  index: number
  card: GameCardData | undefined
  slotWidth: number
  onRemove: (cardId: string) => void
}) {
  const { ref, isDropTarget } = useDroppable({
    id: `deck-slot-${index}`,
    data: { slotIndex: index },
  })

  const measureRef = useRef<HTMLDivElement>(null)
  const measuredWidth = useElementWidth(measureRef)
  const effectiveWidth = measuredWidth || slotWidth

  return (
    <div
      ref={ref}
      role="button"
      tabIndex={0}
      className={cn(
        'relative cursor-pointer rounded-xl border-2 transition-all duration-150',
        card
          ? 'border-amber-400/60 bg-white/10'
          : 'border-dashed border-white/20 bg-white/5',
        isDropTarget && 'scale-105 border-amber-400 ring-2 ring-amber-400/40 bg-amber-400/10',
      )}
      style={{ flex: '1 1 0', minWidth: 0, aspectRatio: '3 / 4' }}
      onClick={() => card?.id && onRemove(card.id)}
    >
      {/* Measurement sentinel — matches the slot's inner dimensions exactly */}
      <div ref={measureRef} className="absolute inset-0 pointer-events-none" aria-hidden="true" />
      {card ? (
        <div className="absolute inset-0 overflow-hidden rounded-[10px]">
          <GameCardPreview card={card} width={effectiveWidth} className="rounded-[10px]" />
        </div>
      ) : (
        <span className="absolute inset-0 flex items-center justify-center text-lg font-light text-white/25">
          +
        </span>
      )}
    </div>
  )
}

// ── Draggable collection card ───────────────────────────────────────────────

const LONG_PRESS_MS = 650
const LONG_PRESS_DELAY_MS = 150

function DraggableCollectionCard({
  card,
  inDeck,
  deckPosition,
  onToggle,
  cardWidth,
  onInspect,
}: {
  card: GameCardData
  inDeck: boolean
  deckPosition: number
  onToggle: (cardId: string) => void
  cardWidth: number
  onInspect: (card: GameCardData) => void
}) {
  const { ref, isDragging } = useDraggable({
    id: `collection-card-${card.id}`,
    data: { card, cardId: card.id },
    feedback: 'move',
  })

  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const didLongPress = useRef(false)
  const [isHolding, setIsHolding] = useState(false)

  const cancelTimer = () => {
    if (timerRef.current) { clearTimeout(timerRef.current); timerRef.current = null }
    setIsHolding(false)
  }

  const handlePointerDown = () => {
    didLongPress.current = false
    setIsHolding(true)
    timerRef.current = setTimeout(() => {
      didLongPress.current = true
      setIsHolding(false)
      onInspect(card)
    }, LONG_PRESS_MS)
  }

  const handleClick = () => {
    cancelTimer()
    if (didLongPress.current) return
    if (card.id) onToggle(card.id)
  }

  return (
    <div
      ref={ref}
      role="button"
      tabIndex={0}
      className={cn(
        'group relative flex cursor-pointer flex-col items-center gap-1 rounded-xl p-1.5 transition-all duration-150',
        inDeck
          ? 'bg-amber-50 dark:bg-amber-900/20 ring-2 ring-amber-400/60 shadow-sm'
          : 'bg-white dark:bg-card hover:bg-[#f5f5f7] dark:hover:bg-muted shadow-[0_1px_3px_rgba(0,0,0,0.06)]',
        isDragging && 'opacity-30 scale-95',
      )}
      style={{ touchAction: 'none' }}
      onPointerDown={handlePointerDown}
      onPointerUp={cancelTimer}
      onPointerLeave={cancelTimer}
      onPointerCancel={cancelTimer}
      onClick={handleClick}
    >
      <div className="relative w-full rounded-lg">
        <motion.div
          animate={{ scale: isHolding ? 1.04 : 1 }}
          transition={isHolding
            ? { duration: LONG_PRESS_MS / 1000, ease: 'linear' }
            : { duration: 0.15, ease: 'easeOut' }
          }
        >
          <GameCardPreview card={card} width={cardWidth} className="mx-auto rounded-lg" />
        </motion.div>
        {/* Long-press progress ring */}
        <AnimatePresence>
          {isHolding && (
            <motion.div
              className="absolute inset-0 hidden items-center justify-center pointer-events-none [@media(pointer:fine)]:flex"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.1, delay: LONG_PRESS_DELAY_MS / 1000 }}
            >
              <svg width="36" height="36" className="drop-shadow-md -rotate-90">
                <circle cx="18" cy="18" r="14" fill="none" stroke="rgba(0,0,0,0.15)" strokeWidth="3" />
                <motion.circle
                  cx="18" cy="18" r="14"
                  fill="none"
                  stroke="white"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeDasharray={2 * Math.PI * 14}
                  initial={{ strokeDashoffset: 2 * Math.PI * 14 }}
                  animate={{ strokeDashoffset: 0 }}
                  transition={{ duration: (LONG_PRESS_MS - LONG_PRESS_DELAY_MS) / 1000, delay: LONG_PRESS_DELAY_MS / 1000, ease: 'linear' }}
                />
              </svg>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <span className="max-w-full truncate text-[10px] font-semibold text-[#2d3137] dark:text-foreground">
        {card.name}
      </span>
      <span className="text-[9px] leading-none text-muted-foreground">
        {RARITY_LABELS[card.rarity]}
      </span>
      {inDeck && (
        <div className="absolute -right-1 -top-1 flex h-5 w-5 items-center justify-center rounded-full bg-amber-400 text-[10px] font-black text-white shadow-sm">
          {deckPosition}
        </div>
      )}
    </div>
  )
}

// ── Auto-save status indicator ──────────────────────────────────────────────

function SaveIndicator({ status }: { status: 'idle' | 'saving' | 'saved' | 'error' }) {
  if (status === 'idle') return null

  if (status === 'saving') {
    return (
      <div className="flex items-center gap-1.5 text-white/60">
        <div className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-white/20 border-t-white/70" />
      </div>
    )
  }

  if (status === 'saved') {
    return (
      <div className="flex items-center gap-1 text-emerald-400 animate-in fade-in duration-200">
        <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
        </svg>
      </div>
    )
  }

  return (
    <span className="text-[11px] font-medium text-red-400">Ошибка</span>
  )
}

// ── Main page ───────────────────────────────────────────────────────────────

function CollectionPage() {
  const navigate = useNavigate()

  const [allCards, setAllCards] = useState<GameCardData[]>([])
  const [activeDeck, setActiveDeck] = useState<Deck | null>(null)
  const [deckCardIds, setDeckCardIds] = useState<string[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [draggingCard, setDraggingCard] = useState<GameCardData | null>(null) // used by DragOverlay
  const [inspectCard, setInspectCard] = useState<GameCardData | null>(null)
  const [autoSaveStatus, setAutoSaveStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle')
  const [dissolveRewards, setDissolveRewards] = useState<Record<string, number>>()
  const lastSavedRef = useRef<string[]>([])

  const deckRowRef = useRef<HTMLDivElement>(null)
  const gridRef = useRef<HTMLDivElement>(null)
  const deckRowWidth = useElementWidth(deckRowRef)
  const gridWidth = useElementWidth(gridRef)

  const deckSlotWidth = useMemo(() => {
    if (!deckRowWidth) return 60
    return Math.floor((deckRowWidth - (DECK_SIZE - 1) * 8) / DECK_SIZE)
  }, [deckRowWidth])

  const collectionCardWidth = useMemo(() => {
    if (!gridWidth) return COLLECTION_CARD_W
    const cellW = Math.floor((gridWidth - 2 * 12) / 3)  // 3 cols, gap-3
    return Math.min(COLLECTION_CARD_W, cellW - 12)       // minus p-1.5 padding
  }, [gridWidth])

  // ── Data loading ──────────────────────────────────────────────────────────

  useEffect(() => {
    const token = getToken()
    if (!token) {
      navigate({ to: '/' })
      return
    }

    Promise.all([getMyCollection(), getActiveDeck()])
      .then(([collection, active]) => {
        setAllCards(collection.map((entry) => ({
          ...apiCardToGameCard(entry.card),
          instanceId: entry.instance_id,
          inActiveDeck: entry.in_active_deck,
        })))
        setActiveDeck(active)
        const ids = active.cards.map((s) => String(s.card.id))
        setDeckCardIds(ids)
        lastSavedRef.current = ids
      })
      .catch((err) => {
        if (err instanceof Error && err.message === 'Unauthorized') {
          navigate({ to: '/' })
          return
        }
        setError(err instanceof Error ? err.message : 'Ошибка загрузки')
      })
      .finally(() => setLoading(false))
  }, [navigate])

  useEffect(() => {
    getDissolveConfig().then((cfg) =>
      setDissolveRewards({
        common: cfg.common,
        rare: cfg.rare,
        epic: cfg.epic,
        legendary: cfg.legendary,
      })
    )
  }, [])

  // ── Autosave ──────────────────────────────────────────────────────────────

  useEffect(() => {
    if (!activeDeck) return
    if (deckCardIds.length !== DECK_SIZE) return

    const saved = [...lastSavedRef.current].sort()
    const current = [...deckCardIds].sort()
    if (saved.length === current.length && saved.every((id, i) => id === current[i])) return

    const timer = setTimeout(async () => {
      setAutoSaveStatus('saving')
      try {
        await updateDeck(activeDeck.id, { card_ids: deckCardIds.map(Number) })
        lastSavedRef.current = [...deckCardIds]
        setAutoSaveStatus('saved')
        setTimeout(() => setAutoSaveStatus((s) => (s === 'saved' ? 'idle' : s)), 1500)
      } catch {
        setAutoSaveStatus('error')
      }
    }, AUTOSAVE_DEBOUNCE_MS)

    return () => clearTimeout(timer)
  }, [activeDeck, deckCardIds])

  // ── Card actions ──────────────────────────────────────────────────────────

  const toggleCard = useCallback((cardId: string) => {
    setDeckCardIds((prev) => {
      if (prev.includes(cardId)) return prev.filter((id) => id !== cardId)
      if (prev.length >= DECK_SIZE) return prev
      return [...prev, cardId]
    })
  }, [])

  const removeFromDeck = useCallback((cardId: string) => {
    setDeckCardIds((prev) => prev.filter((id) => id !== cardId))
  }, [])

  const handleDissolve = useCallback(async (instanceId: string) => {
    const result = await dissolveCard(instanceId)
    setAllCards((prev) => {
      const dissolved = prev.find((c) => c.instanceId === instanceId)
      let updated = prev.filter((c) => c.instanceId !== instanceId)

      if (result.replacement_instance_id) {
        updated = updated.map((c) =>
          c.instanceId === result.replacement_instance_id
            ? { ...c, inActiveDeck: true }
            : c
        )
        const replacement = updated.find((c) => c.instanceId === result.replacement_instance_id)
        if (replacement?.id) {
          setDeckCardIds((ids) => [...ids, replacement.id!])
        }
      }

      if (dissolved?.id) {
        setDeckCardIds((ids) => ids.filter((id) => id !== dissolved.id))
      }
      return updated
    })
    setInspectCard(null)
  }, [])

  // ── DnD handlers ──────────────────────────────────────────────────────────

  const handleDragStart = useCallback((event: DragStartPayload) => {
    const card = event.operation.source?.data?.card as GameCardData | undefined
    setDraggingCard(card ?? null)
  }, [])

  const handleDragEnd = useCallback((event: DragEndPayload) => {
    setDraggingCard(null)
    const target = event.operation.target
    const source = event.operation.source
    if (event.canceled || !target || !source) return

    const cardId = source.data?.cardId as string | undefined
    if (!cardId) return

    const idStr = String(target.id)
    if (!idStr.startsWith('deck-slot-')) return
    const slotIndex = parseInt(idStr.slice('deck-slot-'.length), 10)
    if (Number.isNaN(slotIndex) || slotIndex < 0 || slotIndex >= DECK_SIZE) return

    setDeckCardIds((prev) => {
      const sourceIndex = prev.indexOf(cardId)         // -1 if from collection
      const targetCardId = prev[slotIndex]             // undefined if slot empty

      // Dropped on itself — no-op
      if (targetCardId === cardId) return prev

      // Target slot is empty — insert normally (preserves existing behaviour)
      if (!targetCardId) {
        const without = prev.filter((id) => id !== cardId)
        if (without.length >= DECK_SIZE) return prev   // safety guard (shouldn't trigger)
        const next = [...without]
        next.splice(Math.min(slotIndex, next.length), 0, cardId)
        return next.slice(0, DECK_SIZE)
      }

      // Target slot is occupied
      if (sourceIndex !== -1) {
        // Deck → filled deck slot: swap positions
        const next = [...prev]
        next[sourceIndex] = targetCardId
        next[slotIndex] = cardId
        return next
      }

      // Collection → filled deck slot: replace (displaced card leaves the deck)
      const next = [...prev]
      next[slotIndex] = cardId
      return next
    })
  }, [])

  // ── Derived state ─────────────────────────────────────────────────────────

  const deckCards = deckCardIds
    .map((id) => allCards.find((c) => c.id === id))
    .filter(Boolean) as GameCardData[]

  const collectionCards = allCards.filter((card) => !deckCardIds.includes(card.id!))

  // ── Render ────────────────────────────────────────────────────────────────

  if (loading) {
    return (
      <main className="flex h-dvh items-center justify-center">
        <p className="text-muted-foreground">Загрузка...</p>
      </main>
    )
  }

  if (error) {
    return (
      <main className="flex h-dvh items-center justify-center px-4">
        <p className="text-sm text-destructive">{error}</p>
      </main>
    )
  }

  return (
    <>
    <DragDropProvider
      sensors={isTouchOnlyDevice() ? [] : COLLECTION_POINTER_SENSORS}
      onDragStart={handleDragStart}
      onDragEnd={handleDragEnd}
    >
      <main className="flex h-dvh min-w-0 flex-col overflow-x-hidden bg-[#f0f1f3] dark:bg-background">
        {/* ── Header + Deck Tray (sticky top) ──────────────────────────── */}
        <div className="shrink-0 bg-[#1a1d23]">
          {/* Header bar */}
          <div className="mx-auto flex w-full max-w-[700px] items-center gap-3 px-4 pb-2 pt-3">
            <h1 className="flex-1 truncate text-base font-bold tracking-[-0.02em] text-white">
              Колода
            </h1>
            <SaveIndicator status={autoSaveStatus} />
          </div>

          {/* Deck tray */}
          <div className="mx-auto w-full max-w-[700px] min-w-0 pb-4 pt-1">
            <div ref={deckRowRef} className="flex gap-2 px-4">
              {Array.from({ length: DECK_SIZE }).map((_, i) => (
                <DroppableDeckSlot
                  key={i}
                  index={i}
                  card={deckCards[i]}
                  slotWidth={deckSlotWidth}
                  onRemove={removeFromDeck}
                />
              ))}
            </div>
            <p className="mt-2.5 text-center text-[11px] font-medium text-white/40">
              {deckCardIds.length}/{DECK_SIZE}
            </p>
          </div>
        </div>

        {/* ── Collection grid ───────────────────────────────────────── */}
        <div className="min-w-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-y-contain bg-white dark:bg-background">
          <div className="mx-auto w-full max-w-[700px] min-w-0 px-3 py-3 pb-[calc(7.5rem+env(safe-area-inset-bottom))]">
            {allCards.length === 0 ? (
              <p className="py-16 text-center text-sm text-muted-foreground">У вас пока нет карт</p>
            ) : (
              <>
                <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#8b8e94] dark:text-muted-foreground">
                  Все карты ({collectionCards.length})
                </p>
                <div
                  ref={gridRef}
                  className="grid min-w-0 grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-5"
                >
                  {collectionCards.map((card, index) => (
                    <DraggableCollectionCard
                      key={`${card.id ?? 'card'}-${index}`}
                      card={card}
                      inDeck={false}
                      deckPosition={0}
                      onToggle={toggleCard}
                      cardWidth={collectionCardWidth}
                      onInspect={setInspectCard}
                    />
                  ))}
                </div>
              </>
            )}
          </div>
        </div>

        {/* ── Drag overlay ─────────────────────────────────────────────── */}
        <DragOverlay>
          {draggingCard && (
            // p-1.5 + mx-auto mirror the source DraggableCollectionCard layout so
            // the card image appears at the exact same position — eliminating the snap.
            <div className="pointer-events-none p-1.5">
              <div
                className="rotate-2 drop-shadow-2xl"
                style={{ width: collectionCardWidth, marginInline: 'auto' }}
              >
                <GameCardPreview card={draggingCard} width={collectionCardWidth} className="rounded-lg" />
              </div>
            </div>
          )}
        </DragOverlay>
      </main>
    </DragDropProvider>
    <CardInspectOverlay
      card={inspectCard}
      onClose={() => setInspectCard(null)}
      onDissolve={handleDissolve}
      dissolveRewards={dissolveRewards as any}
      totalCards={allCards.length}
    />
    </>
  )
}
