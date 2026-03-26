import { GameCardView } from '#/components/GameCard'
import { cn } from '#/lib/utils'
import type { GameCardData } from '#/types/card'

const FULL_CARD_WIDTH = 180
const FULL_CARD_HEIGHT = 240

export function GameCardPreview({
  card,
  width,
  className,
}: {
  card: GameCardData
  width: number
  className?: string
}) {
  const scale = width / FULL_CARD_WIDTH

  return (
    <div
      className={cn('relative overflow-hidden', className)}
      style={{ width, aspectRatio: '3 / 4' }}
    >
      <div
        className="absolute left-0 top-0 origin-top-left"
        style={{
          width: FULL_CARD_WIDTH,
          height: FULL_CARD_HEIGHT,
          transform: `scale(${scale})`,
        }}
      >
        <GameCardView card={card} />
      </div>
    </div>
  )
}
