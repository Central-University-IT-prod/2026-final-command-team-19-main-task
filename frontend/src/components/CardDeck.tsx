import type { GameCardData } from '#/types/card'
import { GameCard } from '#/components/GameCard'
import { cn } from '#/lib/utils'
import type { GameCompactLayout } from '#/lib/game-layout'

const FULL_CARD_WIDTH = 180
const FULL_CARD_HEIGHT = 240
const COMPACT_CARD_WIDTH = 104
const COMPACT_CARD_HEIGHT = 139
/** How much of each card is visible (px); larger = less overlap */
const FULL_PEEK = 110
const COMPACT_PEEK = 52

export interface CardDeckProps {
  cards: GameCardData[]
  selectedCard: GameCardData | null
  onSelectCard?: (card: GameCardData) => void
  activeCardId?: string | null
  draggableCards?: boolean
  /** Smaller cards for mobile (112px wide) */
  compact?: boolean
  compactLayout?: GameCompactLayout
  /** Style cards as own (yellow) when true */
  isOwn?: boolean
  /** Visually dim cards and disable interaction */
  disabled?: boolean
  /** Card id to highlight as hinted */
  hintCardId?: string | null
  /** Show cards side-by-side with a gap instead of overlapping fan */
  noOverlap?: boolean
}

function isSameCard(a: GameCardData, b: GameCardData | null): boolean {
  if (!b) return false
  if (a.id != null && b.id != null) return a.id === b.id
  return a === b
}

export function CardDeck({
  cards,
  selectedCard,
  onSelectCard,
  activeCardId,
  draggableCards = true,
  compact,
  compactLayout,
  isOwn,
  disabled,
  hintCardId,
  noOverlap,
}: CardDeckProps) {
  const compactCardWidth = compactLayout?.deckCardWidth ?? COMPACT_CARD_WIDTH
  const compactCardHeight = compactLayout?.deckCardHeight ?? COMPACT_CARD_HEIGHT
  const compactPeek = compactLayout?.deckPeek ?? COMPACT_PEEK
  const compactScale = compactCardWidth / FULL_CARD_WIDTH
  const overlapOffset = compact
    ? -(compactCardWidth - compactPeek)
    : -(FULL_CARD_WIDTH - FULL_PEEK)
  const trackWidth = compactLayout?.deckTrackWidth

  const renderCard = (card: GameCardData, selected: boolean, large?: boolean) => (
    compact ? (
      <div
        className="absolute left-0 top-0 origin-top-left"
        style={{ width: FULL_CARD_WIDTH, height: FULL_CARD_HEIGHT, transform: `scale(${compactScale})` }}
      >
        <GameCard
          {...card}
          cardId={card.id}
          draggable={draggableCards}
          showDraggingState={false}
          selected={selected}
          onClick={() => onSelectCard?.(card)}
          isOwn={isOwn}
        />
      </div>
    ) : (
      <GameCard
        {...card}
        cardId={card.id}
        draggable={draggableCards}
        showDraggingState={false}
        selected={selected}
        onClick={() => onSelectCard?.(card)}
        isOwn={isOwn}
        large={large}
      />
    )
  )

  if (noOverlap) {
    return (
      <div
        className={cn(
          'flex min-h-0 w-full overflow-visible py-2 transition-[opacity,filter] duration-300',
          disabled && 'opacity-50 grayscale-[0.4] pointer-events-none',
        )}
        style={{ touchAction: 'none' }}
      >
        <div className="mx-auto flex items-end justify-center gap-3 px-2 overflow-visible">
          {cards.map((card) => {
            const selected = !disabled && isSameCard(card, selectedCard)
            return (
              <div
                key={card.id ?? card.name}
                className={cn(
                  'shrink-0 relative transition-all duration-150 ease-out',
                  compact && 'rounded-lg overflow-visible',
                  disabled ? 'cursor-default' : 'cursor-pointer',
                  activeCardId === card.id && 'opacity-35 scale-[0.98]',
                  selected && 'scale-105',
                  hintCardId && card.id === hintCardId && !disabled && 'ring-2 ring-amber-400 ring-offset-1 z-20 scale-105 animate-pulse',
                )}
                style={compact ? { width: compactCardWidth, height: compactCardHeight } : undefined}
              >
                {renderCard(card, selected, true)}
              </div>
            )
          })}
        </div>
      </div>
    )
  }

  return (
    <div
      className={cn(
        'flex min-h-0 w-full overflow-visible py-2 transition-[opacity,filter] duration-300',
        disabled && 'opacity-50 grayscale-[0.4] pointer-events-none',
      )}
      style={{ touchAction: 'none' }}
    >
      <div
        className="mx-auto flex shrink-0 justify-center px-2"
        style={trackWidth ? { width: trackWidth + 16 } : undefined}
      >
        <div className="flex items-end justify-center overflow-visible">
          {cards.map((card, index) => {
            const selected = !disabled && isSameCard(card, selectedCard)
            return (
              <div
                key={card.id ?? card.name}
                className={cn(
                  'shrink-0 rounded-xl transition-all duration-150 ease-out',
                  'relative z-10',
                  disabled ? 'cursor-default' : 'cursor-pointer',
                  compact && 'rounded-lg relative overflow-visible',
                  activeCardId === card.id && 'opacity-35 scale-[0.98]',
                  selected && 'scale-105',
                  hintCardId && card.id === hintCardId && !disabled && 'ring-2 ring-amber-400 ring-offset-1 z-20 scale-105 animate-pulse',
                )}
                style={{
                  ...(compact ? { width: compactCardWidth, height: compactCardHeight } : {}),
                  marginLeft: index === 0 ? 0 : overlapOffset,
                }}
              >
                {renderCard(card, selected)}
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
