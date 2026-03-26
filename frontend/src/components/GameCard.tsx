import { useDraggable } from '@dnd-kit/react'
import { motion } from 'motion/react'
import type { CardRarity, GameCardData } from '#/types/card'
import { cn } from '#/lib/utils'

export interface GameCardProps extends GameCardData {
  draggable?: boolean
  cardId?: string
  onClick?: () => void
  showDraggingState?: boolean
  /** highlight with selection border (e.g. in deck) */
  selected?: boolean
  /** true = your card (yellow), false = enemy (black), undefined = neutral */
  isOwn?: boolean
  /** play flip animation when card was just captured */
  playCaptureFlip?: boolean
}

export function GameCardView({
  card,
  isDragging,
  className,
  isOwn,
  playCaptureFlip,
  selected,
}: {
  card: GameCardData
  isDragging?: boolean
  className?: string
  isOwn?: boolean
  playCaptureFlip?: boolean
  selected?: boolean
}) {
  return (
    <GameCardContent
      card={card}
      isDragging={isDragging}
      className={className}
      isOwn={isOwn}
      playCaptureFlip={playCaptureFlip}
      selected={selected}
    />
  )
}

const FRAME = 5

interface RarityTheme {
  frameGradient: string
  glow: string
  placeholderBg: string
  shimmerClass: string | null
  rarityDot: string
}

const rarityThemes: Record<CardRarity, RarityTheme> = {
  common: {
    frameGradient: 'linear-gradient(180deg, #6b6560 0%, #544e48 45%, #3d3832 100%)',
    glow: '0 0 0 1.5px rgba(120,113,108,0.5), 0 4px 12px rgba(0,0,0,0.18)',
    placeholderBg: 'linear-gradient(160deg, #e8e0d4 0%, #c4b89e 50%, #a89878 100%)',
    shimmerClass: null,
    rarityDot: 'bg-stone-400',
  },
  rare: {
    frameGradient: 'linear-gradient(180deg, #4da0d8 0%, #2b7ab8 45%, #1c5a92 100%)',
    glow: '0 0 0 1.5px rgba(56,189,248,0.55), 0 0 14px rgba(14,165,233,0.25), 0 4px 12px rgba(0,0,0,0.15)',
    placeholderBg: 'linear-gradient(160deg, #dbeafe 0%, #93c5fd 50%, #60a5fa 100%)',
    shimmerClass: null,
    rarityDot: 'bg-sky-400',
  },
  epic: {
    frameGradient: 'linear-gradient(180deg, #a855f7 0%, #8b30e0 45%, #6820b0 100%)',
    glow: '0 0 0 1.5px rgba(168,85,247,0.6), 0 0 16px rgba(147,51,234,0.3), 0 4px 12px rgba(0,0,0,0.15)',
    placeholderBg: 'linear-gradient(160deg, #f3e8ff 0%, #c084fc 50%, #a855f7 100%)',
    shimmerClass: 'card-shimmer-epic',
    rarityDot: 'bg-purple-400',
  },
  legendary: {
    frameGradient: 'linear-gradient(180deg, #fbbf24 0%, #e5a00a 35%, #c27f06 70%, #f59e0b 100%)',
    glow: '0 0 0 1.5px rgba(251,191,36,0.65), 0 0 20px rgba(245,158,11,0.35), 0 0 40px rgba(245,158,11,0.15), 0 4px 12px rgba(0,0,0,0.12)',
    placeholderBg: 'linear-gradient(160deg, #fef9c3 0%, #fde047 50%, #f59e0b 100%)',
    shimmerClass: 'card-shimmer',
    rarityDot: 'bg-amber-400',
  },
}

function statColor(v: number): [string, string] {
  if (v <= 1) return ['bg-stone-400', 'text-stone-50']
  if (v <= 3) return ['bg-stone-500', 'text-stone-50']
  if (v <= 5) return ['bg-amber-600', 'text-amber-50']
  if (v <= 7) return ['bg-orange-600', 'text-orange-50']
  return ['bg-rose-600', 'text-rose-50']
}

function CompassStats({
  top,
  right,
  bottom,
  left,
}: {
  top: number
  right: number
  bottom: number
  left: number
}) {
  const badge = (value: number) => {
    const [bg, fg] = statColor(value)
    return (
      <div
        className={cn(
          'flex h-[28px] w-[28px] items-center justify-center rounded-full shadow-md',
          bg,
        )}
      >
        <span
          className={cn('text-[25px] font-black tabular-nums leading-none', fg)}
          style={{ fontFamily: 'ui-monospace, monospace' }}
        >
          {value}
        </span>
      </div>
    )
  }

  return (
    <div className="absolute left-2 top-2 z-10 pointer-events-none">
      <div className="relative" style={{ width: 68, height: 68 }}>
        <div className="absolute inset-[-5px] rounded-full bg-black/30 backdrop-blur-[8px]" />
        <div className="absolute left-1/2 top-[4px] -translate-x-1/2">
          {badge(top)}
        </div>
        <div className="absolute right-[4px] top-1/2 -translate-y-1/2">
          {badge(right)}
        </div>
        <div className="absolute bottom-[4px] left-1/2 -translate-x-1/2">
          {badge(bottom)}
        </div>
        <div className="absolute left-[4px] top-1/2 -translate-y-1/2">
          {badge(left)}
        </div>
      </div>
    </div>
  )
}

const OWN_ACCENT = '#FFDD2A'
const ENEMY_ACCENT = '#e53935'

function GameCardContent({
  card,
  isDragging,
  className,
  isOwn,
  playCaptureFlip = false,
  selected = false,
}: {
  card: GameCardData
  isDragging?: boolean
  className?: string
  isOwn?: boolean
  playCaptureFlip?: boolean
  selected?: boolean
}) {
  const theme = rarityThemes[card.rarity]

  const ownerBorderColor =
    isOwn === true
      ? OWN_ACCENT
      : isOwn === false
        ? ENEMY_ACCENT
        : undefined

  const dragAnimate = isDragging
    ? { y: -10, scale: 1.05, filter: 'drop-shadow(0 24px 32px rgba(0,0,0,0.35))' }
    : { y: 0, scale: 1, filter: 'drop-shadow(0 4px 12px rgba(0,0,0,0.18))' }

  const hasImage = !!card.image?.trim()

  return (
    <motion.article
      className={cn(
        'group relative shrink-0 select-none w-[180px]',
        selected && 'ring-2 ring-primary ring-inset',
        className,
      )}
      style={{ aspectRatio: '3/4', transformStyle: 'preserve-3d' }}
      initial={playCaptureFlip ? { rotateY: 180, ...dragAnimate } : false}
      animate={{
        ...dragAnimate,
        ...(playCaptureFlip ? { rotateY: 0 } : {}),
      }}
      transition={{
        type: 'spring',
        stiffness: 400,
        damping: 30,
        mass: 0.6,
        ...(playCaptureFlip ? { rotateY: { duration: 0.5, ease: [0.33, 1, 0.68, 1] } } : {}),
      }}
    >
      {/* Rarity frame */}
      <div
        className="absolute inset-0 rounded-2xl overflow-hidden"
        style={{
          background: theme.frameGradient,
          boxShadow: theme.glow,
        }}
      >
        {theme.shimmerClass && <div className={theme.shimmerClass} />}
      </div>

      {/* Owner accent border (inner glow) */}
      {ownerBorderColor && (
        <div
          className="absolute rounded-[14px] z-1"
          style={{
            inset: FRAME - 1,
            boxShadow: `inset 0 0 0 3.5px ${ownerBorderColor}, 0 0 14px ${ownerBorderColor}`,
            borderRadius: 14,
            pointerEvents: 'none',
          }}
        />
      )}

      {/* Card interior */}
      <div
        className="absolute overflow-hidden rounded-[12px]"
        style={{ inset: FRAME }}
      >
        {/* Image / placeholder area (~52%) */}
        <div className="relative h-[52%] overflow-hidden">
          {hasImage ? (
            <img
              src={card.image}
              alt={card.name}
              className="absolute inset-0 h-full w-full object-cover"
              draggable={false}
            />
          ) : (
            <div
              className="absolute inset-0 flex items-center justify-center"
              style={{ background: theme.placeholderBg }}
            >
              <span className="text-[42px] font-black uppercase text-white/30 select-none">
                {card.suit ? card.suit[0] : '?'}
              </span>
            </div>
          )}
          <div className="absolute inset-x-0 bottom-0 h-8 bg-linear-to-t from-black/20 to-transparent" />
          {isOwn !== undefined && (
            <div
              className="absolute inset-0 pointer-events-none"
              style={{ background: isOwn ? 'rgba(255,221,42,0.12)' : 'rgba(229,57,53,0.15)' }}
            />
          )}
        </div>

        {/* Bottom info area (~48%) */}
        <div
          className="relative flex h-[48%] flex-col"
          style={{ background: isOwn === true ? '#FFDD2A' : '#1a1d23' }}
        >
          <div className="flex flex-1 flex-col justify-center px-3 py-1.5">
            <span
              className={cn(
                'max-w-full truncate font-bold leading-tight text-[12px] md:text-[20px]',
                isOwn === true ? 'text-[#1a1d23]' : 'text-white',
              )}
              title={card.name}
            >
              {card.name}
            </span>
            {card.description?.trim() && (
              <p className={cn(
                'mt-0.5 line-clamp-1 text-[9px] leading-[13px] md:text-[14px] md:leading-[18px]',
                isOwn === true ? 'text-[#1a1d23]/60' : 'text-white/50',
              )}>
                {card.description.trim()}
              </p>
            )}
            <div className="mt-1.5 flex items-center gap-1.5">
              {card.suit && (
                <span className={cn(
                  'rounded font-bold uppercase tracking-wider px-1.5 py-px text-[8px] md:px-2 md:py-0.5 md:text-[12px]',
                  isOwn === true
                    ? 'bg-[#1a1d23]/10 text-[#1a1d23]/70'
                    : 'bg-white/10 text-white/60',
                )}>
                  {card.suit}
                </span>
              )}
              <div className={cn('h-[6px] w-[6px] md:h-[9px] md:w-[9px] rounded-full', theme.rarityDot)} />
            </div>
          </div>
        </div>
      </div>

      {/* Ownership label */}
      {isOwn !== undefined && (
        <div
          className="absolute top-2 right-2 z-10 pointer-events-none"
        >
          <span
            className={cn(
              'block rounded-md font-black uppercase tracking-widest leading-none',
              'px-[7px] py-[3px] text-[11px] md:px-[10px] md:py-[5px] md:text-[16px]',
            )}
            style={{
              background: isOwn ? '#FFDD2A' : '#e53935',
              color: isOwn ? '#1a1d23' : '#fff',
              boxShadow: '0 1px 4px rgba(0,0,0,0.35)',
            }}
          >
            {isOwn ? 'ВЫ' : 'ВРГ'}
          </span>
        </div>
      )}

      {/* Compass stats overlay */}
      <CompassStats
        top={card.strengthTop}
        right={card.strengthRight}
        bottom={card.strengthBottom}
        left={card.strengthLeft}
      />
    </motion.article>
  )
}

function DraggableGameCardInner({
  card,
  cardId,
  onClick,
  showDraggingState = true,
  selected,
  isOwn,
  playCaptureFlip,
  large,
}: {
  card: GameCardData
  cardId: string
  onClick?: () => void
  showDraggingState?: boolean
  selected?: boolean
  isOwn?: boolean
  playCaptureFlip?: boolean
  large?: boolean
}) {
  const { ref, isDragging } = useDraggable({
    id: cardId,
    data: { card },
    disabled: false,
    feedback: 'move',
  })
  return (
    <div
      ref={ref}
      className="cursor-grab active:cursor-grabbing w-[180px] shrink-0"
      style={{ touchAction: 'none', aspectRatio: '3/4' }}
      onClick={onClick}
    >
      <GameCardContent
        card={card}
        isDragging={showDraggingState ? isDragging : false}
        isOwn={isOwn}
        playCaptureFlip={playCaptureFlip}
        selected={selected}
        large={large}
      />
    </div>
  )
}

export function GameCard({
  draggable = true,
  cardId,
  id: _id,
  onClick,
  showDraggingState = true,
  selected,
  isOwn,
  playCaptureFlip,
  large,
  ...card
}: GameCardProps) {
  const effectiveId = cardId ?? _id ?? 'card-default'
  const cardData: GameCardData = {
    ...card,
    id: effectiveId,
  }

  if (!draggable) {
    return (
      <div onClick={onClick}>
        <GameCardContent
          card={cardData}
          className="cursor-default"
          isOwn={isOwn}
          playCaptureFlip={playCaptureFlip}
          selected={selected}
          large={large}
        />
      </div>
    )
  }

  return (
    <DraggableGameCardInner
      card={cardData}
      cardId={effectiveId}
      onClick={onClick}
      showDraggingState={showDraggingState}
      selected={selected}
      isOwn={isOwn}
      playCaptureFlip={playCaptureFlip}
      large={large}
    />
  )
}
