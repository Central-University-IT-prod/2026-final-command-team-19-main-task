import type { GameCardData } from '#/types/card'
import { useDroppable } from '@dnd-kit/react'
import { GameCard } from '#/components/GameCard'
import { cn } from '#/lib/utils'
import type { GameCompactLayout } from '#/lib/game-layout'

export type GameGridCellValue = GameCardData | null

const FULL_CARD_WIDTH = 180
const FULL_CARD_HEIGHT = 240
const COMPACT_CARD_WIDTH = 96
const COMPACT_CARD_HEIGHT = 116
const GRID_SIZE = 9

export interface GameGridProps {
  value: GameGridCellValue[]
  onCellClick?: (index: number) => void
  /** Smaller cells for mobile (112px instead of 180px) */
  compact?: boolean
  compactLayout?: GameCompactLayout
  /** Optional: owner player_id per cell (for styling own vs opponent) */
  cellOwners?: (number | null)[]
  /** If set, cells with cellOwners[i] === myPlayerId get "own" styling */
  myPlayerId?: number | null
  /** When true, empty cells show as clickable (cursor) */
  cellsClickable?: boolean
  /** Cell indices that were just captured (flip animation) */
  recentlyCapturedIndices?: number[]
  /** Per-cell flip trigger for remounting card to play flip (key = index, value = increment) */
  flipTrigger?: Record<number, number>
  /** Index of the hinted cell (from server hint) */
  hintCellIndex?: number
}

export const getGameGridCellId = (index: number) => `game-grid-cell-${index}`

interface GameGridCellProps {
  index: number
  card: GameGridCellValue
  onClick?: () => void
  compact?: boolean
  compactLayout?: GameCompactLayout
  isOwnCell?: boolean
  clickable?: boolean
  playCaptureFlip?: boolean
  flipTriggerKey?: number
  isHint?: boolean
}

function GameGridCell({
  index,
  card,
  onClick,
  compact,
  compactLayout,
  isOwnCell,
  clickable,
  playCaptureFlip,
  flipTriggerKey,
  isHint,
}: GameGridCellProps) {
  const id = getGameGridCellId(index)
  const { ref, isDropTarget } = useDroppable({
    id,
    data: { index },
    disabled: card != null,
  })
  const size = compact ? (compactLayout?.gridCellWidth ?? COMPACT_CARD_WIDTH) : FULL_CARD_WIDTH
  const height = compact ? (compactLayout?.gridCellHeight ?? COMPACT_CARD_HEIGHT) : FULL_CARD_HEIGHT
  const isEmptyAndClickable = !card && clickable
  const scale = compact ? size / FULL_CARD_WIDTH : 1

  const cardEl = card ? (
    <GameCard
      key={flipTriggerKey != null ? `flip-${index}-${flipTriggerKey}` : `cell-${index}`}
      {...card}
      draggable={false}
      isOwn={isOwnCell}
      playCaptureFlip={playCaptureFlip}
    />
  ) : null

  return (
    <div
      ref={ref}
      role={isEmptyAndClickable ? 'button' : undefined}
      className={cn(
        'flex items-center justify-center transition-colors',
        card
          ? 'relative overflow-visible border-0'
          : 'rounded-2xl border border-dashed border-muted-foreground/40 bg-muted/40',
        compact && !card && 'relative',
        !card && isDropTarget && 'border-primary bg-primary/10',
        isEmptyAndClickable && 'cursor-pointer hover:bg-primary/15 hover:border-primary/60',
        isHint && !card && 'border-amber-400 border-2 bg-amber-400/25 animate-pulse shadow-[0_0_12px_2px_rgba(251,191,36,0.35)]',
      )}
      style={{ width: size, height }}
      onClick={onClick}
    >
      {card ? (
        compact ? (
          <div
            className="absolute left-0 top-0 origin-top-left"
            style={{
              width: FULL_CARD_WIDTH,
              height: FULL_CARD_HEIGHT,
              transform: `scale(${scale})`,
            }}
          >
            {cardEl}
          </div>
        ) : (
          cardEl
        )
      ) : (
        isHint ? (
          <span className={cn('text-center text-amber-400', compact ? 'px-2 text-[10px]' : 'px-2 text-xs')}>
            {compact ? 'Карту сюда' : 'Перетащите карту сюда'}
          </span>
        ) : null
      )}
    </div>
  )
}

export function GameGrid({
  value,
  onCellClick,
  compact,
  compactLayout,
  cellOwners,
  myPlayerId,
  cellsClickable,
  recentlyCapturedIndices,
  flipTrigger,
  hintCellIndex,
}: GameGridProps) {
  return (
    <div
      className={cn('grid grid-cols-3', !compact && 'gap-4')}
      style={compact ? { gap: compactLayout?.gridGap ?? 6 } : undefined}
    >
      {value.slice(0, GRID_SIZE).map((cell, index) => (
        <GameGridCell
          key={index}
          index={index}
          card={cell}
          onClick={onCellClick ? () => onCellClick(index) : undefined}
          compact={compact}
          compactLayout={compactLayout}
          isOwnCell={
            cell && cellOwners && myPlayerId != null
              ? cellOwners[index] === myPlayerId
              : undefined
          }
          clickable={cellsClickable && !cell}
          playCaptureFlip={recentlyCapturedIndices?.includes(index)}
          flipTriggerKey={flipTrigger?.[index]}
          isHint={hintCellIndex === index}
        />
      ))}
    </div>
  )
}
